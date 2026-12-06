#!/bin/sh
exec ssh -o ConnectTimeout=8 -o HostKeyAlias=192.168.0.105 deck@192.168.0.106 "$@"
