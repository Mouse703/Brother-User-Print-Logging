# Brother User Print Logging

Dockerized Python service that logs **per-user print statistics** from Brother printers and publishes the data to **MQTT** for use with **Home Assistant**, Node-RED, or other automation platforms.

The app uses Selenium to authenticate to the Brother web interface, downloads the Secure Function Lock CSV report, aggregates print counters per user, and publishes the results via MQTT on demand.

---

## Features

* Automatically downloads Brother CSV reports
* Aggregates print usage per user (total, B&W, color)
* Publishes results to MQTT topics
* Trigger-based execution via MQTT
* Fully Dockerized (works great on TrueNAS SCALE)
* Per-run logging and error screenshots

---

## Supported Printers

Designed for Brother printers that expose:

* CSV export via web admin interface

(Other Brother models may work if the web UI structure is similar.)

---

## How It Works

1. App listens to an MQTT **trigger topic**
2. On trigger:

   * Logs into the printer web UI
   * Downloads the statistics CSV
   * Maps printer usernames to logical users
   * Publishes aggregated print stats to MQTT
3. Logs and errors are saved per run

### Environment Variables

Add the following **Environment Variables** in the app configuration:

| Name                 | Example Value                   |
| -------------------- | ------------------------------- |
| `MQTT_BROKER`        | `192.168.1.10`                  |
| `MQTT_PORT`          | `1883`                          |
| `MQTT_USERNAME`      | `mqtt_user`                     |
| `MQTT_PASSWORD`      | `mqtt_password`                 |
| `MQTT_TOPIC_BASE`    | `printer/userdata`              |
| `MQTT_TRIGGER_TOPIC` | `printer/trigger`               |
| `PRINTER_URL`        | `http://printer.local`          |
| `PRINTER_PASSWORD`   | `printer_admin_password`        |
| `USER_MAPPING_JSON`  | `{"Alice":"alice","Bob":"bob"}` |
| `DOWNLOAD_DIR`       | `/app/downloads`                |
| `LOG_DIR`            | `/app/logs`                     |

**Important:**
`USER_MAPPING_JSON` must be valid JSON and entered on **one single line**.

---

### Storage Configuration

Persistent storage is required for downloaded CSV files and logs.

Add **Host Path Volumes**:

| Host Path                                     | Container Path   |
| --------------------------------------------- | ---------------- |
| `/mnt/<pool>/brother-print-logging/downloads` | `/app/downloads` |
| `/mnt/<pool>/brother-print-logging/logs`      | `/app/logs`      |

Example:

```
/mnt/tank/apps/brother-print-logging/downloads
/mnt/tank/apps/brother-print-logging/logs
```

---

### Networking

* **Network Mode**: Host Network
* No ports need to be exposed
* Ensure the container can reach:

  * The printer IP
  * The MQTT broker

---

### Start the App

Deploy the application.

Once running:

* The container stays active
* It waits for MQTT trigger messages
* Logs are written immediately to the logs directory

---

### Triggering a Run

Publish one of the following payloads to the trigger topic:

**Topic**:
`printer/trigger`

**Payload**:
`true`
or
`start`

The application will:

* Download the CSV
* Aggregate user print totals
* Publish results to MQTT