FROM maven:3.9.9-eclipse-temurin-17

RUN groupadd --system demo \
    && useradd --system --gid demo --create-home demo \
    && mkdir /workspace \
    && chown demo:demo /workspace
WORKDIR /workspace
COPY --chown=demo:demo pom.xml .
COPY --chown=demo:demo src ./src
USER demo
CMD ["mvn", "-q", "test"]
