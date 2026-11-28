pipeline {
  agent any
  options { disableConcurrentBuilds(); timeout(time: 10, unit: 'MINUTES') }
  stages {
    stage('Checkout') { steps { checkout scm } }
    stage('Image security') {
      steps { sh 'POSTGRES_PASSWORD=ci-validation-placeholder IMAGE_TAG=$GIT_COMMIT sh scripts/check_images.sh' }
    }
    stage('Foundation validation') {
      steps {
        sh 'POSTGRES_PASSWORD=ci-validation-placeholder docker compose config --quiet'
        sh 'python3 -m venv .venv-ci'
        sh '.venv-ci/bin/python -m pip install -r requirements-dev.lock.txt'
        sh '.venv-ci/bin/python scripts/check_foundation.py'
      }
    }
  }
  post { failure { echo 'Foundation failed; no delivery stages configured.' } }
}
