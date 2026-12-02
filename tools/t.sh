#!/bin/bash
# usage: t.sh <tag> [extra env...]   -> runs enroll example for ~T seconds
D=/tmp/claude-1000/-home-andreas/4d8ac978-07bf-4b88-b27e-be3bd543a328/scratchpad/dump/$1; shift
B=$HOME/.cache/yay/libfprint-goodixtls511-git/src/libfprint-goodixtls511-git/build
mkdir -p $D; chmod 777 $D; cd $D; rm -f img_*.bin
printf '6\nn\n' | sudo env G_MESSAGES_DEBUG=all GOODIX_DUMP_DIR=$D LD_LIBRARY_PATH=$B/libfprint "$@" timeout ${T:-15} $B/examples/enroll > $D/log 2>&1
echo rc=$?
