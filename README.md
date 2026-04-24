# ⚡ EV Charging Station SIL Test Suite

> Software-in-the-Loop (SIL) test framework for validating EV charging station firmware behavior using OCPP 1.6 protocol simulation, automated pytest test suites, and a Django + MySQL results dashboard.

![Dashboard](docs/screenshots/dashboard.png)

## 🏗️ Architecture

```
┌─────────────────────────────┐     ┌─────────────────────────────┐
│   OCPP 1.6 Charger          │     │   Automated Test Suite      │
│   Simulator (Python)        │────▶│   (pytest, 53 tests)        │
│                              │     │                              │
│   • State machine            │     │   • State transitions        │
│   • Meter value simulation   │     │   • Fault injection          │
│   • Fault injection          │     │   • Transaction lifecycle    │
│   • OCPP message generation  │     │   • Boundary/edge cases      │
└─────────────────────────────┘     └──────────────┬──────────────┘
                                                    │ JSON Report
                                                    ▼
                                    ┌─────────────────────────────┐
                                    │   Django Dashboard          │
                                    │   (MySQL / SQLite)          │
                                    │                              │
                                    │   • Pass rate trends         │
                                    │   • Category breakdown       │
                                    │   • Bug tracker              │
                                    │   • Run detail views         │
                                    └─────────────────────────────┘
```

## 🔌 OCPP Charger Simulator

The simulator implements core **OCPP 1.6** (Open Charge Point Protocol) message types and state machine behavior without requiring physical hardware.

### State Machine
```
Available → Preparing → Charging → Finishing → Available
                 ↘ Faulted (overcurrent, ground fault, thermal, timeout)
                     ↘ Available (after reset)
```

### Simulated OCPP Messages
| Message | Direction | Description |
|---------|-----------|-------------|
| `BootNotification` | CP → CS | Charger announces identity on startup |
| `StatusNotification` | CP → CS | Reports connector status changes |
| `StartTransaction` | CP → CS | Initiates a charging session |
| `StopTransaction` | CP → CS | Ends a charging session |
| `MeterValues` | CP → CS | Periodic energy/power readings |
| `Heartbeat` | CP ↔ CS | Keepalive ping |
| `RemoteStartTransaction` | CS → CP | Central system starts charging |
| `RemoteStopTransaction` | CS → CP | Central system stops charging |
| `Reset` | CS → CP | Soft/hard reset of charger |

### Simulated Meter Values
- **Voltage** (V) — with realistic ±2V noise
- **Current** (A) — follows charging curve (ramp-up → steady → taper)
- **Power** (kW) — calculated from V × I
- **Energy** (kWh) — cumulative energy delivered
- **Temperature** (°C) — heat generation and ambient cooling model
- **State of Charge** (%) — battery SoC simulation (60 kWh pack)

### Fault Injection
| Fault Type | Trigger | Expected Response |
|------------|---------|-------------------|
| Overcurrent | Current > 32A | Emergency stop, Faulted state |
| Ground Fault | GFCI residual current > 30mA | Emergency stop, Faulted state |
| Over Temperature | Connector temp > 85°C | Thermal shutdown, Faulted state |
| Communication Timeout | No heartbeat response | Offline mode |
| Voltage Anomaly | Voltage < 100V during charge | Faulted state |

## 🧪 Automated Test Suite

**53 tests** organized into 4 categories:

### Test Categories
| Category | Tests | Description |
|----------|-------|-------------|
| State Transitions | 11 | OCPP state machine validation, boot sequence |
| Fault Handling | 12 | Safety-critical fault injection & recovery |
| Transactions | 16 | Start/stop lifecycle, remote commands, metering |
| Edge Cases | 14 | Boundary conditions, double-start, plug disconnect |

### Running Tests
```bash
# Run all tests with verbose output
python -m pytest tests/ -v

# Run specific category
python -m pytest tests/test_fault_handling.py -v

# Generate JSON report for dashboard
python -m pytest tests/ --json-report --json-report-file=reports/results.json
```

## 📊 Results Dashboard

Django web application for visualizing test results and tracking bugs.

### Dashboard Home
![Dashboard](docs/screenshots/dashboard.png)
![Dashboard Bottom](docs/screenshots/dashboard_bottom.png)

### Run Detail
![Run Detail](docs/screenshots/run_detail.png)

### Test History
![Test History](docs/screenshots/test_history.png)

### Bug Tracker
![Bug Tracker](docs/screenshots/bug_tracker.png)

### Pages
| Page | URL | Description |
|------|-----|-------------|
| Dashboard | `/` | Overview with pass rate trends and charts |
| Run Detail | `/runs/<id>/` | Detailed results for a specific test run |
| Test History | `/tests/` | Filterable history of all test results |
| Bug Tracker | `/bugs/` | Bug list with status filters |
| File Bug | `/bugs/new/` | Create a new bug report |

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- pip

### Setup
```bash
# Clone the repository
git clone https://github.com/Samkwt/EV-Embedded-Charger.git
cd EV-Embedded-Charger

# Install dependencies
pip install -r requirements.txt

# Run the test suite
python -m pytest tests/ -v --json-report --json-report-file=reports/results.json

# Set up the dashboard
cd dashboard
python manage.py migrate
python manage.py import_results ../reports/results.json --firmware 1.0.0

# Start the dashboard
python manage.py runserver
# Visit http://127.0.0.1:8000/
```

### MySQL Configuration (Production)
```bash
# Set environment variables for MySQL
export DB_ENGINE=mysql
export DB_NAME=ev_charger_tests
export DB_USER=root
export DB_PASSWORD=yourpassword
export DB_HOST=127.0.0.1
export DB_PORT=3306

# Create database
mysql -u root -p -e "CREATE DATABASE ev_charger_tests;"

# Run migrations
cd dashboard
python manage.py migrate
```

## 🔄 CI/CD

GitHub Actions automatically runs the test suite on every push and pull request.

```yaml
# Tests run on: push to main/develop, all PRs
# Artifacts: JUnit XML + JSON reports uploaded
# Summary: Test results posted to PR summary
```

## 📁 Project Structure
```
ev-charger-sil-test-suite/
├── simulator/                    # OCPP 1.6 charger simulator
│   ├── chargepoint.py            # Main ChargePoint state machine
│   ├── connector.py              # Connector model with OCPP statuses
│   ├── meter_values.py           # Simulated electrical readings
│   ├── ocpp_messages.py          # OCPP 1.6 message types
│   └── fault_injector.py         # Fault injection utilities
├── tests/                        # pytest test suite (53 tests)
│   ├── conftest.py               # Shared fixtures
│   ├── test_state_transitions.py # State machine tests
│   ├── test_fault_handling.py    # Fault injection tests
│   ├── test_transactions.py      # Transaction lifecycle tests
│   └── test_edge_cases.py        # Boundary condition tests
├── dashboard/                    # Django web application
│   ├── config/                   # Django project settings
│   ├── results/                  # Test results app
│   │   ├── models.py             # TestRun, TestResult, Bug models
│   │   ├── views.py              # Dashboard views
│   │   └── management/commands/  # import_results command
│   ├── templates/                # HTML templates
│   └── static/css/               # Dashboard styles
├── reports/                      # Generated test reports
├── .github/workflows/ci.yml      # GitHub Actions CI
├── requirements.txt
└── README.md
```

## 🛠️ Technologies

| Technology | Usage |
|------------|-------|
| **Python 3.11** | Simulator, tests, Django backend |
| **pytest** | Automated test framework |
| **Django 5.0** | Results dashboard web framework |
| **MySQL / SQLite** | Test results database |
| **Chart.js** | Dashboard visualizations |
| **GitHub Actions** | CI/CD pipeline |

## 📖 Key Concepts

- **Software-in-the-Loop (SIL)**: Testing embedded software logic without physical hardware by simulating the hardware environment in software.
- **OCPP 1.6**: Open Charge Point Protocol — the industry-standard communication protocol between EV charging stations and central management systems.
- **Fault Injection Testing**: Deliberately introducing faults to verify the system handles them safely — critical for safety-certified embedded systems.

## License

MIT
