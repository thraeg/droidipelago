/*
 * droidipelago-loopback.so: keeps an emulator's control port on this device.
 *
 * Two emulators Droidipelago runs open a control port on every network and have no setting for the address:
 * RetroArch's network command port (UDP 55355: WRITE_CORE_MEMORY, QUIT ...) and snes9x-nwa's network-access
 * server (TCP 48879 and the next ports, IPv6 with IPv4 too: memory writes, reset). DroidDeck's session shares
 * Android's network, so anyone on the same Wi-Fi could reach them. The launcher preloads this library into
 * those two emulators only, with DROIDIPELAGO_LOOPBACK_PORTS naming their ports ("55355", "48879-48888";
 * commas between several). A bind() to the any-address on one of those ports becomes the same bind on the
 * loopback address; every other bind() is left alone. An IPv6 socket is bound to ::ffff:127.0.0.1, so the
 * IPv4 connections SNI makes to 127.0.0.1 still reach it (::1 if the socket takes IPv6 only). SNI, the bridge,
 * ra_wait.py and the launcher's self-tests already connect to 127.0.0.1.
 *
 * Built by build/05-runtime.sh into the launcher layer (preload/). Part of Droidipelago: MIT (LICENSE).
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <netinet/in.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>

static int listed(int port)
{
    const char *p = getenv("DROIDIPELAGO_LOOPBACK_PORTS");
    while (p && *p) {
        char *end;
        long lo = strtol(p, &end, 10), hi = lo;
        if (end == p)
            return 0;
        if (*end == '-')
            hi = strtol(end + 1, &end, 10);
        if (port >= lo && port <= hi)
            return 1;
        p = *end == ',' ? end + 1 : end;
        if (*end && *end != ',')
            return 0;
    }
    return 0;
}

int bind(int fd, const struct sockaddr *addr, socklen_t len)
{
    static int (*real)(int, const struct sockaddr *, socklen_t);
    if (!real)
        real = (int (*)(int, const struct sockaddr *, socklen_t))dlsym(RTLD_NEXT, "bind");
    if (addr && addr->sa_family == AF_INET && len >= (socklen_t)sizeof(struct sockaddr_in)) {
        struct sockaddr_in a;
        memcpy(&a, addr, sizeof a);
        if (a.sin_addr.s_addr == htonl(INADDR_ANY) && listed(ntohs(a.sin_port))) {
            a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
            return real(fd, (const struct sockaddr *)&a, sizeof a);
        }
    }
    if (addr && addr->sa_family == AF_INET6 && len >= (socklen_t)sizeof(struct sockaddr_in6)) {
        struct sockaddr_in6 a;
        memcpy(&a, addr, sizeof a);
        if (!memcmp(&a.sin6_addr, &in6addr_any, sizeof a.sin6_addr) && listed(ntohs(a.sin6_port))) {
            static const unsigned char mapped[16] = {0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0xff, 0xff, 127, 0, 0, 1};
            memcpy(&a.sin6_addr, mapped, sizeof mapped);
            int r = real(fd, (const struct sockaddr *)&a, sizeof a);
            if (r == 0 || errno != EINVAL)
                return r;
            a.sin6_addr = in6addr_loopback;          /* an IPv6-only socket cannot take ::ffff:127.0.0.1 */
            return real(fd, (const struct sockaddr *)&a, sizeof a);
        }
    }
    return real(fd, addr, len);
}
