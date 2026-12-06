#!/bin/sh
# dump.sh NAME : copies the emulator's 32 MB of game memory to NAME.bin here
./deck.sh 'python3 -c "
import sys
sys.stdout.buffer.write(open(\"/proc/3554/fd/21\",\"rb\").read(32*1024*1024))" > /tmp/ramdump.bin' && scp -q -o HostKeyAlias=192.168.0.105 deck@192.168.0.106:/tmp/ramdump.bin "$1.bin" && ls -l "$1.bin"
