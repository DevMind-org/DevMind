import os

SONARQUBE_URL = os.getenv(
    "SONARQUBE_URL",
    "http://host.docker.internal:9000"
)

SONARQUBE_TOKEN = os.getenv("SONARQUBE_TOKEN")