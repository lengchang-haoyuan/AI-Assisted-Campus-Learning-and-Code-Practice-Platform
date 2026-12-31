FROM eclipse-temurin:21.0.9_10-jdk-jammy
COPY Runner.java run.sh /opt/
RUN javac -encoding UTF-8 /opt/Runner.java
USER 65534:65534
WORKDIR /tmp
ENTRYPOINT ["/bin/sh", "/opt/run.sh"]
