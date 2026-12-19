/*
 * touch_flip.c — Lightweight exclusive touchscreen page-turner for Kindle 8 (KT3, armel)
 *
 * Exclusively grabs ONLY the touchscreen (/dev/input/event*) via EVIOCGRAB so taps
 * never leak through to Kindle's underlying lab126_gui (preventing accidental home
 * screen redraws or book launches), while leaving the physical Power button untouched.
 *
 * Gestures (normalized 0.0..1.0 portrait coordinates):
 *   - Tap Top Strip (y < 0.14)              -> release grab, run "<script> touch_exit", exit 0
 *   - Swipe Left  or Tap Right (x >= 0.62)  -> run "<script> next"
 *   - Swipe Right or Tap Left  (x <= 0.38)  -> run "<script> prev"
 *   - Tap Center  (0.38 < x < 0.62)         -> run "<script> toggle_slide"
 *
 * Build for Kindle 8 (FW 5.16.2.1.1, armel soft-float, Linux 3.0.35):
 *   python3 -m ziglang cc -target arm-linux-musleabi -mcpu=cortex_a9 -O2 -static -s \
 *       -Wall -Wextra -o kindle-extension/aicanvas/bin/touch_flip \
 *       kindle-extension/aicanvas/src/touch_flip.c
 */

#include <errno.h>
#include <fcntl.h>
#include <linux/input.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/select.h>
#include <sys/time.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

#ifndef EVIOCGRAB
#define EVIOCGRAB _IOW('E', 0x90, int)
#endif

#ifndef ABS_MT_POSITION_X
#define ABS_MT_POSITION_X 0x35
#endif
#ifndef ABS_MT_POSITION_Y
#define ABS_MT_POSITION_Y 0x36
#endif
#ifndef ABS_MT_TRACKING_ID
#define ABS_MT_TRACKING_ID 0x39
#endif
#ifndef BTN_TOUCH
#define BTN_TOUCH 0x14a
#endif

#define TEST_BIT(bit, array) (((array)[(bit) / 8] >> ((bit) % 8)) & 1)

static volatile sig_atomic_t g_stop = 0;

static void handle_signal(int sig) {
    (void)sig;
    g_stop = 1;
}

static uint64_t now_ms(void) {
    struct timeval tv;
    gettimeofday(&tv, NULL);
    return (uint64_t)tv.tv_sec * 1000ULL + (uint64_t)(tv.tv_usec / 1000);
}

typedef struct {
    int fd;
    char path[64];
    char name[128];
    int use_mt;
    int min_x, max_x;
    int min_y, max_y;
} TouchDev;

static int open_touch_device(TouchDev *dev) {
    memset(dev, 0, sizeof(*dev));
    dev->fd = -1;

    for (int i = 0; i < 16; i++) {
        char path[64];
        snprintf(path, sizeof(path), "/dev/input/event%d", i);
        int fd = open(path, O_RDONLY | O_NONBLOCK);
        if (fd < 0) {
            continue;
        }

        unsigned char evbits[(EV_MAX + 7) / 8 + 1];
        unsigned char absbits[(ABS_MAX + 7) / 8 + 1];
        memset(evbits, 0, sizeof(evbits));
        memset(absbits, 0, sizeof(absbits));

        if (ioctl(fd, EVIOCGBIT(0, sizeof(evbits)), evbits) < 0 ||
            !TEST_BIT(EV_ABS, evbits)) {
            close(fd);
            continue;
        }

        if (ioctl(fd, EVIOCGBIT(EV_ABS, sizeof(absbits)), absbits) < 0) {
            close(fd);
            continue;
        }

        int has_mt = TEST_BIT(ABS_MT_POSITION_X, absbits) && TEST_BIT(ABS_MT_POSITION_Y, absbits);
        int has_st = TEST_BIT(ABS_X, absbits) && TEST_BIT(ABS_Y, absbits);
        if (!has_mt && !has_st) {
            close(fd);
            continue;
        }

        struct input_absinfo ax, ay;
        memset(&ax, 0, sizeof(ax));
        memset(&ay, 0, sizeof(ay));

        int code_x = has_mt ? ABS_MT_POSITION_X : ABS_X;
        int code_y = has_mt ? ABS_MT_POSITION_Y : ABS_Y;
        if (ioctl(fd, EVIOCGABS(code_x), &ax) < 0 || ioctl(fd, EVIOCGABS(code_y), &ay) < 0) {
            close(fd);
            continue;
        }

        /* Fallback to Kindle 8 native 600x800 if driver reports 0..0 */
        if (ax.maximum <= ax.minimum) {
            ax.minimum = 0;
            ax.maximum = 600;
        }
        if (ay.maximum <= ay.minimum) {
            ay.minimum = 0;
            ay.maximum = 800;
        }

        dev->fd = fd;
        dev->use_mt = has_mt;
        dev->min_x = ax.minimum;
        dev->max_x = ax.maximum;
        dev->min_y = ay.minimum;
        dev->max_y = ay.maximum;
        snprintf(dev->path, sizeof(dev->path), "%s", path);
        if (ioctl(fd, EVIOCGNAME(sizeof(dev->name)), dev->name) < 0) {
            snprintf(dev->name, sizeof(dev->name), "unknown");
        }
        return 0;
    }

    return -1;
}

static void drain_events(int fd) {
    struct input_event ev;
    while (read(fd, &ev, sizeof(ev)) == (ssize_t)sizeof(ev)) {
        /* discard queued bounce events while action ran */
    }
}

static void run_script_action(const char *script_path, const char *action) {
    if (!script_path || !script_path[0]) {
        printf("%s\n", action);
        fflush(stdout);
        return;
    }
    pid_t pid = fork();
    if (pid == 0) {
        execl("/bin/sh", "sh", script_path, action, (char *)NULL);
        _exit(127);
    } else if (pid > 0) {
        int status = 0;
        while (waitpid(pid, &status, 0) < 0 && errno == EINTR) {
            /* wait until action finishes */
        }
    }
}

int main(int argc, char **argv) {
    const char *script_path = NULL;
    int probe_only = 0;

    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--exec") == 0 && i + 1 < argc) {
            script_path = argv[++i];
        } else if (strcmp(argv[i], "--probe") == 0) {
            probe_only = 1;
        }
    }

    TouchDev dev;
    if (open_touch_device(&dev) != 0) {
        fprintf(stderr, "[touch_flip] ERROR: No touchscreen /dev/input/event* found\n");
        return 1;
    }

    fprintf(stderr,
            "[touch_flip] Detected %s (%s) mt=%d X=[%d..%d] Y=[%d..%d]\n",
            dev.path, dev.name, dev.use_mt, dev.min_x, dev.max_x, dev.min_y, dev.max_y);
    fflush(stderr);

    if (probe_only) {
        close(dev.fd);
        return 0;
    }

    struct sigaction sa;
    memset(&sa, 0, sizeof(sa));
    sa.sa_handler = handle_signal;
    sigaction(SIGTERM, &sa, NULL);
    sigaction(SIGINT, &sa, NULL);
    sigaction(SIGHUP, &sa, NULL);

    if (ioctl(dev.fd, EVIOCGRAB, 1) < 0) {
        fprintf(stderr, "[touch_flip] WARN: EVIOCGRAB failed (%s), continuing ungrabbed\n", strerror(errno));
    } else {
        fprintf(stderr, "[touch_flip] Exclusive touchscreen grab active (tap top strip to exit)\n");
    }
    fflush(stderr);

    int in_touch = 0;
    int have_start = 0;
    int have_cur = 0;
    int start_x = 0, start_y = 0;
    int cur_x = 0, cur_y = 0;
    int got_x = 0, got_y = 0;
    uint64_t last_action_ms = 0;

    while (!g_stop) {
        fd_set rfds;
        FD_ZERO(&rfds);
        FD_SET(dev.fd, &rfds);
        struct timeval tv;
        tv.tv_sec = 0;
        tv.tv_usec = 500000; /* 500ms wake to check g_stop */

        int rc = select(dev.fd + 1, &rfds, NULL, NULL, &tv);
        if (rc <= 0) {
            continue;
        }

        struct input_event ev;
        ssize_t n;
        while ((n = read(dev.fd, &ev, sizeof(ev))) == (ssize_t)sizeof(ev)) {
            int trigger_release = 0;

            if (ev.type == EV_ABS) {
                if (ev.code == ABS_MT_POSITION_X || ev.code == ABS_X) {
                    cur_x = ev.value;
                    got_x = 1;
                } else if (ev.code == ABS_MT_POSITION_Y || ev.code == ABS_Y) {
                    cur_y = ev.value;
                    got_y = 1;
                } else if (ev.code == ABS_MT_TRACKING_ID) {
                    if (ev.value >= 0) {
                        in_touch = 1;
                    } else if (in_touch) {
                        trigger_release = 1;
                    }
                }
                if (got_x && got_y) {
                    have_cur = 1;
                    if (!have_start) {
                        start_x = cur_x;
                        start_y = cur_y;
                        have_start = 1;
                    }
                    if (!in_touch) {
                        in_touch = 1;
                    }
                }
            } else if (ev.type == EV_KEY && ev.code == BTN_TOUCH) {
                if (ev.value == 1) {
                    in_touch = 1;
                } else if (ev.value == 0 && in_touch) {
                    trigger_release = 1;
                }
            }

            if (trigger_release) {
                in_touch = 0;
                uint64_t t = now_ms();
                if (have_cur && (t - last_action_ms >= 420)) {
                    double span_x = (double)(dev.max_x - dev.min_x);
                    double span_y = (double)(dev.max_y - dev.min_y);
                    double nx0 = (double)(start_x - dev.min_x) / span_x;
                    double ny0 = (double)(start_y - dev.min_y) / span_y;
                    double nx1 = (double)(cur_x - dev.min_x) / span_x;
                    double ny1 = (double)(cur_y - dev.min_y) / span_y;
                    double dx = nx1 - nx0;
                    double dy = ny1 - ny0;
                    double adx = dx < 0 ? -dx : dx;
                    double ady = dy < 0 ? -dy : dy;

                    const char *action = NULL;
                    int should_exit = 0;

                    if (ny0 < 0.14 && ny1 < 0.14 && adx < 0.25) {
                        action = "touch_exit";
                        should_exit = 1;
                    } else if (adx > 0.14 && adx > ady) {
                        action = (dx < 0) ? "next" : "prev";
                    } else if (nx1 >= 0.62) {
                        action = "next";
                    } else if (nx1 <= 0.38) {
                        action = "prev";
                    } else {
                        action = "toggle_slide";
                    }

                    fprintf(stderr,
                            "[touch_flip] Gesture (%.2f,%.2f)->(%.2f,%.2f) => %s\n",
                            nx0, ny0, nx1, ny1, action);
                    fflush(stderr);
                    last_action_ms = t;

                    if (should_exit) {
                        ioctl(dev.fd, EVIOCGRAB, 0);
                        close(dev.fd);
                        run_script_action(script_path, action);
                        return 0;
                    }

                    run_script_action(script_path, action);
                    drain_events(dev.fd);
                    last_action_ms = now_ms();
                }

                have_start = 0;
                have_cur = 0;
                got_x = 0;
                got_y = 0;
            }
        }
    }

    ioctl(dev.fd, EVIOCGRAB, 0);
    close(dev.fd);
    fprintf(stderr, "[touch_flip] Stopped cleanly\n");
    return 0;
}
