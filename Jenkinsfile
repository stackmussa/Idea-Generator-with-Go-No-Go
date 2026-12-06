pipeline {
  agent any
  options { disableConcurrentBuilds(); timeout(time: 45, unit: 'MINUTES') }
  triggers {
    pollSCM('H/2 * * * *')
    cron('0 2 * * *')
  }
  parameters {
    choice(name: 'TARGET_SERVICE', choices: ['web-ui', 'gateway', 'verdict-engine'], description: 'Targeted service to build, scan, and roll out')
    booleanParam(name: 'SIMULATE_ROLLBACK_TEST', defaultValue: false, description: 'Fail smoke test after rollout to verify automated kubectl rollout undo')
    booleanParam(name: 'RUN_EVAL', defaultValue: false, description: 'Run Kubernetes retrieval evaluation job manually (runs automatically on nightly TimerTrigger)')
  }
  environment {
    OLLAMA_HOST_IP = '192.168.65.254'
    K8S_NAMESPACE = 'idea-validator'
    DOCKER_BUILDKIT = '1'
  }
  stages {
    stage('Checkout') {
      steps {
        script {
          def scmVars = checkout scm
          env.GIT_COMMIT = scmVars.GIT_COMMIT
          env.TAG = scmVars.GIT_COMMIT.take(7)
          env.SELECTED_SERVICE = params.TARGET_SERVICE ?: 'web-ui'
          env.RUN_ROLLBACK_DRILL = "${params.SIMULATE_ROLLBACK_TEST ?: false}"
        }
      }
    }
    stage('Image security') {
      steps {
        sh 'POSTGRES_PASSWORD=ci-validation-placeholder IMAGE_TAG="${GIT_COMMIT}" sh scripts/check_images.sh'
      }
    }
    stage('Foundation validation') {
      steps {
        sh 'POSTGRES_PASSWORD=ci-validation-placeholder docker compose config --quiet'
        sh '[ -x .venv-ci/bin/python ] || python3 -m venv .venv-ci'
        sh '[ -x .venv-ci/bin/ruff ] || .venv-ci/bin/python -m pip install -r requirements-dev.lock.txt'
        sh '.venv-ci/bin/python scripts/check_foundation.py'
        sh '.venv-ci/bin/python -m ruff check k8s/step7b/render.py scripts/check_foundation.py'
      }
    }
    stage('Build and tag SHA image') {
      steps {
        sh 'TARGET_SERVICE="${SELECTED_SERVICE}" IMAGE_TAG="${TAG}" sh scripts/jenkins_deploy.sh build'
      }
    }
    stage('Scan SHA image') {
      steps {
        sh 'TARGET_SERVICE="${SELECTED_SERVICE}" IMAGE_TAG="${TAG}" sh scripts/jenkins_deploy.sh scan'
      }
    }
    stage('Deploy to Minikube') {
      steps {
        script {
          env.DEPLOY_STARTED = 'true'
        }
        withCredentials([file(credentialsId: 'idea-validator-kubeconfig', variable: 'KUBECONFIG')]) {
          sh 'TARGET_SERVICE="${SELECTED_SERVICE}" IMAGE_TAG="${TAG}" OLLAMA_HOST_IP="${OLLAMA_HOST_IP}" sh scripts/jenkins_deploy.sh deploy'
        }
      }
    }
    stage('Smoke test') {
      steps {
        withCredentials([file(credentialsId: 'idea-validator-kubeconfig', variable: 'KUBECONFIG')]) {
          sh 'K8S_NAMESPACE="${K8S_NAMESPACE}" SIMULATE_ROLLBACK_TEST="${RUN_ROLLBACK_DRILL}" sh scripts/jenkins_smoke.sh'
        }
      }
    }
    stage('Nightly evaluation') {
      when {
        anyOf {
          triggeredBy 'TimerTrigger'
          expression { return params.RUN_EVAL }
        }
      }
      steps {
        withCredentials([file(credentialsId: 'idea-validator-kubeconfig', variable: 'KUBECONFIG')]) {
          sh 'K8S_NAMESPACE="${K8S_NAMESPACE}" OLLAMA_HOST_IP="${OLLAMA_HOST_IP}" sh scripts/jenkins_eval.sh'
        }
      }
    }
  }
  post {
    failure {
      script {
        if (env.DEPLOY_STARTED == 'true') {
          echo 'Deployment or smoke test failed; executing automated Kubernetes rollback.'
          withCredentials([file(credentialsId: 'idea-validator-kubeconfig', variable: 'KUBECONFIG')]) {
            sh 'TARGET_SERVICE="${SELECTED_SERVICE}" K8S_NAMESPACE="${K8S_NAMESPACE}" sh scripts/jenkins_deploy.sh rollback'
            sh 'K8S_NAMESPACE="${K8S_NAMESPACE}" SIMULATE_ROLLBACK_TEST=false sh scripts/jenkins_smoke.sh'
          }
        } else {
          echo 'Pipeline failed before deployment; cluster state unchanged.'
        }
      }
    }
    always {
      sh 'rm -rf output/security/ci/*.tar output/eval-job.yaml'
    }
  }
}
