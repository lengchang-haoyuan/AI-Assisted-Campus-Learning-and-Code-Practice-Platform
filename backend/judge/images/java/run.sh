#!/bin/sh
set -eu
if [ "$1" = compile ]; then
    cat > Solution.java
    mkdir classes
    javac -J-XX:ActiveProcessorCount=1 -J-Xmx128m -proc:none -encoding UTF-8 -d classes Solution.java || exit 20
    jar -J-XX:ActiveProcessorCount=1 -J-Xmx64m cf student.jar -C classes .
    cat student.jar
else
    IFS= read -r args
    cat > student.jar
    exec java -XX:ActiveProcessorCount=1 -XX:+UseSerialGC -Xmx96m -Xss512k -cp /opt:student.jar Runner "$args"
fi
