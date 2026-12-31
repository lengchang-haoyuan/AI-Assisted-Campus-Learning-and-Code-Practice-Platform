#!/bin/sh
set -eu
cd "$(dirname "$0")/images"
docker build --network=none -t scholarhub-python:3.12.12 python
docker build --network=none -t scholarhub-java:21.0.9-10 java
