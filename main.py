import os
import shutil
import csv
from datetime import datetime
import time
import json
import logging
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from selenium.webdriver.firefox.options import Options
import paho.mqtt.client as mqtt

# -----------------------------
# Configuration from environment
# -----------------------------
MQTT_BROKER = os.environ["MQTT_BROKER"]
MQTT_PORT = int(os.environ["MQTT_PORT"])
MQTT_USERNAME = os.environ["MQTT_USERNAME"]
MQTT_PASSWORD = os.environ["MQTT_PASSWORD"]
MQTT_TOPIC_BASE = os.environ["MQTT_TOPIC_BASE"]
TRIGGER_TOPIC = os.environ["MQTT_TRIGGER_TOPIC"]

PRINTER_URL = os.environ["PRINTER_URL"]
PRINTER_PASSWORD = os.environ["PRINTER_PASSWORD"]

USER_MAPPING_JSON = os.environ["USER_MAPPING_JSON"]

DOWNLOADS_FOLDER = os.environ.get("DOWNLOAD_DIR", "./downloads")
LOG_DIR = os.environ.get("LOG_DIR", "./logs")
DOWNLOADED_FILE = os.path.join(DOWNLOADS_FOLDER, "secure30_lock.csv")

os.makedirs(DOWNLOADS_FOLDER, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)

# -----------------------------
# Logging setup
# -----------------------------
timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
log_file = os.path.join(LOG_DIR, f"printlog_{timestamp}.log")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.FileHandler(log_file), logging.StreamHandler()]
)

# -----------------------------
# Parse user mapping
# -----------------------------
try:
    user_mapping = json.loads(USER_MAPPING_JSON)
    logging.info("Using user mapping from environment variable.")
except json.JSONDecodeError as e:
    logging.exception(f"Invalid USER_MAPPING_JSON: {e}")
    raise

# -----------------------------
# Utility: wait for CSV download
# -----------------------------
def wait_for_file(file_path, timeout=30):
    start_time = time.time()
    while not os.path.exists(file_path):
        if time.time() - start_time > timeout:
            raise FileNotFoundError(f"CSV not found after {timeout}s")
        time.sleep(1)
    logging.info(f"CSV file found: {file_path}")

# -----------------------------
# CSV download via Selenium
# -----------------------------
def download_csv_with_webdriver():
    logging.info("Starting Selenium WebDriver to download CSV file...")

    options = Options()
    options.add_argument("--headless")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.set_preference("webdriver_accept_untrusted_certs", True)
    options.set_preference("webdriver_assume_untrusted_issuer", True)
    options.set_preference("security.enterprise_roots.enabled", True)
    options.set_preference("browser.download.folderList", 2)
    options.set_preference("browser.download.dir", DOWNLOADS_FOLDER)
    options.set_preference("browser.helperApps.neverAsk.saveToDisk", "text/csv,application/csv")
    options.set_preference("browser.download.manager.showWhenStarting", False)

    driver = webdriver.Firefox(options=options)

    try:
        driver.get(PRINTER_URL)
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.ID, "LogBox"))
        ).send_keys(PRINTER_PASSWORD)
        driver.find_element(By.ID, "login").click()
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.ID, "mainContent"))
        )

        admin_tab = WebDriverWait(driver, 15).until(
            EC.element_to_be_clickable((By.XPATH, "//a[contains(@href, '/admin/password.html')]"))
        )
        admin_tab.click()

        last_counter_tab = WebDriverWait(driver, 15).until(
            EC.element_to_be_clickable((By.XPATH, "//a[contains(@href, '/admin/secure_function_lock_last_counter_record_30.html')]"))
        )
        last_counter_tab.click()

        export_button = WebDriverWait(driver, 15).until(
            EC.presence_of_element_located(
                (By.XPATH, '//form[@action="/admin/secure30_lock.csv"]//input[@value="Export to CSV file"]')
            )
        )
        driver.execute_script("arguments[0].scrollIntoView(true);", export_button)
        time.sleep(1)
        export_button.click()
        logging.info("CSV export triggered.")

        wait_for_file(DOWNLOADED_FILE, timeout=30)

    except Exception as e:
        screenshot_path = os.path.join(LOG_DIR, f"selenium_error_{timestamp}.png")
        driver.save_screenshot(screenshot_path)
        logging.exception(f"Error during CSV download. Screenshot saved at {screenshot_path}")
        raise

    finally:
        driver.quit()
        logging.info("WebDriver closed.")

# -----------------------------
# Publish CSV data to MQTT
# -----------------------------
def publish_to_mqtt(file_path):
    logging.info("Starting MQTT publishing...")
    client = mqtt.Client()
    if MQTT_USERNAME and MQTT_PASSWORD:
        client.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD)
    client.connect(MQTT_BROKER, MQTT_PORT, 60)
    logging.info("Connected to MQTT broker.")

    try:
        user_data = {}
        with open(file_path, newline='', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            for row in reader:
                user = user_mapping.get(row['Name'])
                if user:
                    if user not in user_data:
                        user_data[user] = {"total": 0, "total_bw": 0, "total_color": 0}
                    user_data[user]["total"] += int(row['Current Total'])
                    user_data[user]["total_bw"] += int(row['Current B&W'])
                    user_data[user]["total_color"] += int(row['Current Color'])

        for user, subtopics in user_data.items():
            for subtopic, value in subtopics.items():
                topic = f"{MQTT_TOPIC_BASE}/{user}/{subtopic}"
                retries = 3
                while retries > 0:
                    result = client.publish(topic, value)
                    if result.rc == 0:
                        logging.info(f"Published {value} to {topic}")
                        break
                    else:
                        logging.warning(f"Failed to publish {value} to {topic}, retrying...")
                        retries -= 1
                        time.sleep(2)
                if retries == 0:
                    logging.error(f"Failed to publish {value} to {topic} after multiple attempts.")
                time.sleep(1)
    finally:
        client.disconnect()
        logging.info("Disconnected from MQTT broker.")

# -----------------------------
# MQTT trigger callback
# -----------------------------
def on_message(client, userdata, msg):
    logging.info(f"MQTT message received on {msg.topic}: {msg.payload.decode()}")
    if msg.payload.decode().lower() in ["true", "1", "start"]:
        logging.info("Trigger received! Running print log process...")
        try:
            download_csv_with_webdriver()
            publish_to_mqtt(DOWNLOADED_FILE)
            logging.info("Process completed successfully.")
        except Exception as e:
            logging.exception(f"Error during triggered process: {e}")

# -----------------------------
# Main: MQTT subscription loop
# -----------------------------
def main():
    logging.info("Starting MQTT listener...")
    client = mqtt.Client()
    if MQTT_USERNAME and MQTT_PASSWORD:
        client.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD)

    client.connect(MQTT_BROKER, MQTT_PORT, 60)
    client.subscribe(TRIGGER_TOPIC)
    client.on_message = on_message

    logging.info(f"Listening for MQTT triggers on {TRIGGER_TOPIC}...")
    client.loop_forever()

if __name__ == "__main__":
    main()