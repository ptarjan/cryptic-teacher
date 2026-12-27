#!/bin/bash
# Run one command at the lowest CPU share: tools/low_cpu.sh CMD [ARG...]
#
# In a cgroup with a CPU share of its own (a room's) the process's nice counts,
# so it is a plain renice and the command stays in the caller's process group:
# a time limit that kills the group takes the command with it. In a session of
# its own it ran on after the kill, holding the caller's lock.
# In the container's root cgroup `nice -n 19` alone does nothing (autogroups:
# the CPU is split between sessions by each session's nice), and deprioritizing
# the caller's own pid would lower its whole session, the unit around it too.
# So there the command gets a session of its own (setsid), which
# /app/tools/deprioritize.sh lowers to nice 19, group and process, before the
# exec. Where either is missing (macOS) it is a plain renice. The exit status
# is the command's; open descriptors (a held flock) pass through. Disk I/O
# drops to the idle class too (ionice -c3, Linux only): the bridge stalled
# behind the burn's reads (#web-app 11-01).
cgroup=$(sed -n 's/^0:://p' "${CT_CGROUP_FILE:-/proc/self/cgroup}" 2>/dev/null)
if [ -n "$cgroup" ] && [ "$cgroup" != / ] && [ -e "${CT_CGROUP_ROOT:-/sys/fs/cgroup}$cgroup/cpu.weight" ]; then
  renice -n 19 $$ >/dev/null 2>&1
else
  if [ -z "${LOW_CPU_SESSION:-}" ] && command -v setsid >/dev/null 2>&1; then
    LOW_CPU_SESSION=1 exec setsid -w "$0" "$@"
  fi
  unset LOW_CPU_SESSION
  /app/tools/deprioritize.sh -q 19 $$ 2>/dev/null || renice -n 19 $$ >/dev/null 2>&1
fi
command -v ionice >/dev/null 2>&1 && ionice -c3 -p $$ 2>/dev/null
exec "$@"
