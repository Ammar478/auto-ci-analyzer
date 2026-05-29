# Comprehensive Guide to GitLab MR Integrations

This guide provides instructions and examples for integrating various testing reports and artifacts into your GitLab Merge Requests (MRs). For each feature, we'll cover:
- A brief description
- How to implement it in `.gitlab-ci.yml`
- How it typically appears in the GitLab MR UI

**Note on GitLab Tiers**: Many of the advanced UI integrations (like dedicated widgets or reports within the MR view) are available in GitLab Premium or Ultimate. Features available in all tiers will still provide value through job logs and downloadable artifacts.

## 1. Accessibility Testing

### Description
Automatically scans web pages for common accessibility issues (A11y), helping ensure your application is usable by people with disabilities. GitLab uses Pa11y internally for its accessibility scanning.

### Implementation (.gitlab-ci.yml)
You'll typically use a tool like Pa11y and configure your job to output its results in a format GitLab can ingest (specifically `gl-accessibility.json`).

```yaml
# .gitlab-ci.yml
variables:
  # Replace with the URL of your review app or staging environment
  ACCESSIBILITY_WEBSITE_URL: "http://${CI_COMMIT_REF_SLUG}.${APPS_DOMAIN}" # Example for review apps

accessibility:
  stage: test
  image: node:18-alpine # Or an image with Node.js and npm/yarn
  script:
    - npm install -g pa11y pa11y-reporter-json # Install pa11y and the JSON reporter
    # Ensure your application is running and accessible at ACCESSIBILITY_WEBSITE_URL
    # This might involve waiting for a review app to deploy in a previous stage.
    - echo "Running Pa11y on $ACCESSIBILITY_WEBSITE_URL"
    # Example: Test a single page. You might need to test multiple pages.
    # The output file MUST be gl-accessibility.json
    - pa11y --reporter json "$ACCESSIBILITY_WEBSITE_URL" > gl-accessibility.json || true # Allow job to pass to see report
  artifacts:
    when: always
    reports:
      accessibility: gl-accessibility.json
    paths: # Optionally keep the HTML report too
      - pa11y_report.html
  rules:
    - if: $CI_MERGE_REQUEST_ID
```

### Prerequisites
- A running instance of your application to test (e.g., a Review App).

### Key Points
- The job installs pa11y and pa11y-reporter-json
- It runs pa11y against a specified URL
- The output is saved as `gl-accessibility.json`, which GitLab specifically looks for
- Using `|| true` allows the job to pass even if accessibility issues are found, so the report is still generated and viewable. You can remove this if you want the pipeline to fail on issues

### GitLab UI Appearance
- **All Tiers**: The `gl-accessibility.json` (and any other generated reports like `pa11y_report.html`) will be available as downloadable job artifacts
- **GitLab Premium/Ultimate**:
  - An Accessibility section may appear in the MR widget, summarizing findings (e.g., number of errors, warnings, notices)
  - A full accessibility report tab might be available in the pipeline view

## 2. Browser Performance Testing

### Description
Measures the performance of your web pages directly in the browser, using tools like Google Lighthouse or Sitespeed.io. GitLab has built-in support for Lighthouse.

### Implementation (.gitlab-ci.yml)
GitLab provides a Browser-Performance.gitlab-ci.yml template.

```yaml
# .gitlab-ci.yml
include:
  - template: Jobs/Browser-Performance.gitlab-ci.yml

# Variables for the Browser-Performance job
variables:
  # URL of the page to test. Often a review app URL.
  PERFORMANCE_WEBSITE_URL: "http://${CI_COMMIT_REF_SLUG}.${APPS_DOMAIN}" # Example

# The included template defines a `performance` job
# You might need to adjust the `stage` or other parameters
# by overriding the job definition if needed.
performance:
  variables:
    URL: $PERFORMANCE_WEBSITE_URL # Pass the URL to the job
  rules:
    - if: $CI_MERGE_REQUEST_ID
```

### Prerequisites
- A running web application accessible via URL

### Key Points
- The template uses Sitespeed.io by default, which internally runs Lighthouse among other tools
- It generates a `performance.json` file and an HTML report

### GitLab UI Appearance
- **All Tiers**: HTML performance reports (from Sitespeed.io) are available as downloadable job artifacts. The `performance.json` is also available
- **GitLab Premium/Ultimate**:
  - The MR widget displays a Performance section showing key metrics (e.g., Lighthouse performance score) and how they changed compared to the target branch
  - A "Performance" tab in the pipeline view provides more details

## 3. Load Performance Testing

### Description
Simulates user traffic to your application to identify performance bottlenecks under stress. Tools like k6, JMeter, or Gatling are common.

### Implementation (.gitlab-ci.yml)
Example using k6. GitLab can parse a `load_performance.json` for basic MR widget integration.

```yaml
# .gitlab-ci.yml
load_test:
  stage: test
  image:
    name: grafana/k6:latest
    entrypoint: ['']
  script:
    # Ensure your application is running and accessible
    # - apk add --no-cache curl # If you need to wait for an app
    # - while ! curl -sSf http://my-app/health; do echo "Waiting for app..."; sleep 5; done

    # Write your k6 script (e.g., script.js) or fetch it
    # For this example, a simple inline script:
    - echo '
      import http from "k6/http";
      import { check, sleep } from "k6";
      export const options = {
        vus: 10, // 10 virtual users
        duration: "30s", // for 30 seconds
        summaryTrendStats: ["avg", "min", "med", "max", "p(90)", "p(95)", "p(99)"],
      };
      export default function() {
        let res = http.get("YOUR_APP_URL_HERE"); // Replace with your app URL
        check(res, { "status was 200": (r) => r.status == 200 });
        sleep(1);
      }' > script.js

    # Run k6 and output results to GitLab-compatible JSON and an HTML report
    - k6 run script.js --summary-export=gl-load-performance.json --out json=k6_results.json
    # You can also generate an HTML report if your k6 version/setup supports it
    # e.g., using k6-reporter (npm install -g k6-reporter; k6-reporter ...)
    # For simplicity, we focus on the JSON output here.
  artifacts:
    when: always
    paths:
      - gl-load-performance.json
      - k6_results.json # Full k6 JSON output
      # - k6_report.html # If you generate an HTML report
    reports:
      load_performance: gl-load-performance.json # For MR widget integration
  rules:
    - if: $CI_MERGE_REQUEST_ID
```

### Prerequisites
- A running application to test
- A k6 test script (`script.js` in this example)

### Key Points
- The job runs k6
- `--summary-export=gl-load-performance.json` creates a summary file GitLab can parse

### GitLab UI Appearance
- **All Tiers**: `gl-load-performance.json` and other generated files (like `k6_results.json` or HTML reports) are available as downloadable job artifacts. Job logs will show k6 summary output
- **GitLab Premium/Ultimate**: The MR widget may show a Load Performance section with key metrics from `gl-load-performance.json` (e.g., RPS, failure rate, latency percentiles)

## 4. Code Coverage

### Description
Measures the percentage of your codebase that is executed by your automated tests.

### Implementation (.gitlab-ci.yml)
This depends heavily on your programming language and testing framework. The general approach is:
- Run tests with coverage enabled
- Configure GitLab to parse the coverage percentage from the job log OR use a Cobertura XML report

Example (Parsing from job log - generic):
```yaml
# .gitlab-ci.yml
test_with_coverage:
  stage: test
  image: appropriate/image-for-your-stack # e.g., python:3.9
  script:
    # - pip install pytest pytest-cov (for Python example)
    # - pytest --cov --cov-report term-missing (Python example command)
    - echo "Running tests and generating coverage..."
    - echo "Coverage: 75.3%" # Your test runner should output this
  coverage: '/Coverage:\s*(\d+\.?\d*)%/' # Regex to extract coverage
  artifacts:
    reports: # For Cobertura (Optional, but provides more detail)
      cobertura: coverage.xml # Path to your Cobertura XML report
  rules:
    - if: $CI_MERGE_REQUEST_ID
```

### Prerequisites
- Your test runner must be configured to output coverage data

### Key Points
- The `coverage:` keyword uses a regular expression to find the coverage percentage in the job's console output
- Alternatively, or in addition, providing a Cobertura XML file via `artifacts:reports:cobertura` allows GitLab to display more detailed coverage information and visualizations

### GitLab UI Appearance
- **All Tiers**:
  - The job log will show the coverage percentage if your script outputs it
  - The coverage percentage (extracted by the regex) is displayed on the Jobs page and the Pipeline graph
  - If Cobertura XML is provided, it's available as an artifact
- **GitLab Premium/Ultimate**:
  - The MR widget shows the code coverage percentage and the change in coverage introduced by the MR
  - Diff annotations can show which lines are covered/uncovered
  - Coverage history graphs are available under Project Analytics > Repository

## 5. Code Quality

### Description
Automatically analyzes your source code for style issues, complexity, duplication, and potential bugs using tools like CodeClimate or SonarQube. GitLab has a built-in Code Quality feature that uses a CodeClimate-compatible engine.

### Implementation (.gitlab-ci.yml)
GitLab provides a Code-Quality.gitlab-ci.yml template.

```yaml
# .gitlab-ci.yml
include:
  - template: Jobs/Code-Quality.gitlab-ci.yml

# The included template defines a `code_quality` job.
# It runs automatically if your project has a supported language/framework.
# You can customize it if needed:
code_quality:
  rules:
    - if: $CI_MERGE_REQUEST_ID
  variables:
    # CODECLIMATE_DEV: "true" # Enable debug logs for Code Climate engine
    # REPORT_FORMAT: html # Generate an HTML report in addition to gl-code-quality-report.json
  # You might need to specify SOURCE_CODE if it's not the project root.
  # SOURCE_CODE: "src/"
```

### Prerequisites
- Supported language/framework in your repository (e.g., Ruby, Python, JavaScript, Java, PHP, etc.)
- Docker/Socket binding might be required if you use `CODECLIMATE_DOCKER_TIMEOUT`

### Key Points
- The template automatically detects your codebase and runs relevant linters
- It generates a `gl-code-quality-report.json` file

### GitLab UI Appearance
- **All Tiers**: The `gl-code-quality-report.json` is available as a downloadable job artifact. If you enable `REPORT_FORMAT: html`, an HTML report will also be available
- **GitLab Premium/Ultimate**:
  - The MR widget shows a Code Quality section detailing new, fixed, or existing issues introduced by the changes
  - A "Code Quality" report is available in the pipeline view

## 6. Display Arbitrary Job Artifacts (artifacts:expose_as)

### Description
Allows you to expose a specific job artifact with a direct link in the MR UI. This is useful for making important reports or files easily accessible.

### Implementation (.gitlab-ci.yml)
```yaml
# .gitlab-ci.yml
build_documentation:
  stage: build
  script:
    - echo "Building documentation..."
    - mkdir public
    - echo "My Awesome Doc Page" > public/index.html
    - echo "Another Page" > public/another_page.html
  artifacts:
    paths:
      - public/ # Path to the artifact(s)
    expose_as: 'Documentation Preview' # Name that appears in the MR
    # You can also expose a single file:
    # expose_as: 'Main Doc Page'
    # path_override: public/index.html # (Optional) if you want to point to a specific file within the exposed path
  rules:
    - if: $CI_MERGE_REQUEST_ID
```

### GitLab UI Appearance
- **All Tiers**:
  - In the MR, within the relevant job's section of the pipeline widget, a button/link with the name specified in `expose_as` (e.g., "Documentation Preview") will appear
  - Clicking it will take you to the artifact
  - This also appears on the job details page

## 7. Unit Test Reports

### Description
Provides a summary and detailed view of your unit test results directly within the MR. GitLab primarily supports JUnit XML format for this.

### Implementation (.gitlab-ci.yml)
Ensure your test runner outputs a JUnit XML report.

```yaml
# .gitlab-ci.yml
rspec_tests: # Example for Ruby RSpec
  stage: test
  image: ruby:3.0
  script:
    - bundle install
    # Configure RSpec to output JUnit format, e.g., using rspec_junit_formatter gem
    # Add `gem 'rspec_junit_formatter'` to Gemfile
    # Command: bundle exec rspec --format RspecJunitFormatter --out rspec.xml
    - echo "Running RSpec tests..."
    - mkdir -p tmp/tests # Ensure directory exists
    - bundle exec rspec --format RspecJunitFormatter --out tmp/tests/rspec.xml || true # Allow job to continue to upload report
  artifacts:
    when: always
    reports:
      junit: tmp/tests/rspec.xml # Path to your JUnit XML report(s)
      # You can specify multiple files or a glob pattern:
      # junit:
      #   - rspec.xml
      #   - "**/junit-*.xml"
  rules:
    - if: $CI_MERGE_REQUEST_ID
```

### Prerequisites
- Your testing framework must be able to generate reports in JUnit XML format

### Key Points
- The `artifacts:reports:junit` keyword tells GitLab where to find the test reports
- Using `|| true` ensures that reports are uploaded even if some tests fail

### GitLab UI Appearance
- **All Tiers**:
  - The MR widget shows a summary of test results (e.g., "Test summary: 100 tests, 2 failures, 5 skipped")
  - You can click on the summary to see details of failed tests
  - The "Tests" tab in the pipeline view provides a full overview of all tests

## 8. License Scanning (License Compliance)

### Description
Scans your project's dependencies to identify their licenses and check them against a defined policy (e.g., to disallow certain licenses or allow only approved ones). This typically uses CycloneDX SBOMs.

### Implementation (.gitlab-ci.yml)
GitLab provides a License-Scanning.gitlab-ci.yml template.

```yaml
# .gitlab-ci.yml
include:
  - template: Jobs/License-Scanning.gitlab-ci.yml

# The included template defines a `license_scanning` job.
# It usually runs automatically for supported project types.
# You might need to configure `SETUP_CMD` if your project requires custom setup steps
# before dependency analysis can occur.
license_scanning:
  rules:
    - if: $CI_MERGE_REQUEST_ID
  # variables:
  #   LICENSE_SCANNING_SETUP_CMD: "bundle install --deployment" # Example for Ruby
```

### Prerequisites
- Supported package managers (e.g., npm, Maven, pip, Bundler, Go modules)

### Key Points
- The job generates a `gl-license-scanning-report.json` file
- You can configure license policies at the project or group level in GitLab's UI (Secure > Policies)

### GitLab UI Appearance
- **All Tiers**: The `gl-license-scanning-report.json` is available as a job artifact
- **GitLab Ultimate**:
  - The MR widget shows a License Compliance section detailing any new, unapproved, or denied licenses introduced
  - A "Licenses" tab in the pipeline view shows all detected licenses
  - The Secure > License Compliance page provides an overview of all licenses in the project

## 9. Metrics Reports

### Description
Allows you to display custom metrics from your CI jobs directly in the MR widget. This can be anything from build size, custom performance indicators, or any numerical data you want to track.

### Implementation (.gitlab-ci.yml)
The job needs to generate an artifact named `metrics.txt` in a specific format.

```yaml
# .gitlab-ci.yml
generate_custom_metrics:
  stage: test # Or any appropriate stage
  image: alpine
  script:
    - echo "Generating custom metrics..."
    # Example metrics:
    - echo "my_custom_metric 25.5" > metrics.txt
    - echo "another_metric 100" >> metrics.txt
    - echo "build_size_kb 12345" >> metrics.txt
    # You can also include a text string for the metric, which will be displayed as is.
    - echo "deployment_target Staging Environment" >> metrics.txt
    # For metrics that change, you can show the delta
    - echo "test_cases_passed 150 10" >> metrics.txt # 150 is current, 10 is delta from target
  artifacts:
    reports:
      metrics: metrics.txt
  rules:
    - if: $CI_MERGE_REQUEST_ID
```

Format for `metrics.txt`:
- Each line is `metric_name metric_value [metric_delta]` or `metric_name metric_text_value`
- `metric_value` should be numeric
- `metric_delta` (optional) is numeric and shows the change from the target branch

### GitLab UI Appearance
- **All Tiers**: `metrics.txt` is available as a job artifact
- **GitLab Premium/Ultimate**: The MR widget displays a Metrics section showing each metric, its value, and its change (if delta is provided)

## 10. Fail Fast Testing

### Description
This is a strategy rather than a specific report. It means structuring your CI/CD pipeline so that quick, critical tests (like linters, unit tests) run early. If they fail, the pipeline stops immediately, saving resources and providing faster feedback.

### Implementation (.gitlab-ci.yml)
This is achieved through pipeline structure using stages and the `needs` keyword.

```yaml
# .gitlab-ci.yml
stages:
  - lint
  - unit_test
  - build
  - integration_test
  - deploy_review
  # ... other stages

lint_code:
  stage: lint
  script:
    - echo "Linting..."
    - exit 1 # Simulate a failure
  # allow_failure: false is the default, so if this job fails, pipeline stops.

run_unit_tests:
  stage: unit_test
  # 'needs: []' means it only waits for the stage, but if you had specific jobs:
  # needs: ["lint_code"] # This job would not run if lint_code fails (unless lint_code has allow_failure:true)
  script:
    - echo "Running unit tests..."
    - exit 0

build_app:
  stage: build
  needs: ["run_unit_tests"] # Only run if unit tests (and by extension, linting) passed
  script:
    - echo "Building..."
    - exit 0

# ... other jobs depending on earlier successes
```

### GitLab UI Appearance
- **All Tiers**:
  - The pipeline graph in the MR and pipeline views will clearly show the point of failure
  - Jobs in later stages (or jobs that need the failed job) will not start, often marked as "skipped" or "blocked"
  - This provides immediate visual feedback that the pipeline halted early due to a critical failure

By implementing these integrations, your Merge Requests will become much richer sources of information, enabling more confident and informed decisions during code review and merging. Remember to consult the official GitLab documentation for the most up-to-date details and advanced configurations. 