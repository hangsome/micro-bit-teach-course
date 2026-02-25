from microbit import *

try:
    import dht11
except ImportError:
    while True:
        display.show("E")
        sleep(2000)


class Obloq(object):
    def __init__(self):
        self.ip_address = ""
        self.last_join_response = None
        self.last_tcp_response = None

    def connect_wifi(self, ssid, password, timeout_ms):
        uart.write('AT+CWMODE_CUR=1\r\n')
        sleep(500)
        uart.write('AT+CWJAP_CUR="%s","%s"\r\n' % (ssid, password))
        sleep(timeout_ms)
        if uart.any():
            join_response = uart.readall()
            self.last_join_response = join_response
        uart.write('AT+CIFSR\r\n')
        sleep(2000)
        if not uart.any():
            return False
        payload = str(uart.readall(), "UTF-8")
        parts = payload.split('"')
        if len(parts) > 1 and parts[1] and parts[1][0] == "1":
            self.ip_address = parts[1]
            return True
        return False

    def open_tcp(self, ip, port):
        uart.write('AT+CIPMUX=0\r\n')
        sleep(500)
        uart.write('AT+CIPSTART="TCP","%s",%s\r\n' % (ip, port))
        sleep(3000)
        uart.write('AT+CIPMODE=1\r\n')
        sleep(500)
        uart.write('AT+CIPSEND\r\n')
        sleep(1500)
        if uart.any():
            tcp_response = uart.readall()
            self.last_tcp_response = tcp_response

    def get(self, path, timeout_ms):
        uart.write("GET /" + path + "\r\n\r\n")
        sleep(timeout_ms)
        if not uart.any():
            return 404, "NO RESPONSE"
        response = str(uart.readall(), "UTF-8")
        return 200, response


def read_temp(pin):
    try:
        reading = dht11.read(pin)
        if reading and reading[0] is not None:
            return reading[0]
    except Exception:
        return None
    return None


WIFI_SSID = "home-wifi"
WIFI_PASSWORD = "home-wifi-password"
SERVER_IP = "server-ip-address"
SERVER_PORT = 8088
DEVICE_ID = "soil-001"
SAMPLE_INTERVAL_MS = 5000

DHT_PIN = pin12
SOIL_PIN = pin1

uart.init(baudrate=115200, bits=8, parity=None, stop=1, tx=pin15, rx=pin16)
wifi = Obloq()

while not wifi.connect_wifi(WIFI_SSID, WIFI_PASSWORD, 10000):
    display.show(".")
    sleep(1200)

display.show(Image.SMILE)
wifi.open_tcp(SERVER_IP, SERVER_PORT)

while True:
    temp_c = read_temp(DHT_PIN)
    moisture_raw = SOIL_PIN.read_analog()

    if temp_c is None:
        display.show("T")
        sleep(1200)
        continue

    path = (
        "api/upload?device_id=%s&temp_c=%s&moisture_raw=%s&sample_ms=%s"
        % (DEVICE_ID, str(temp_c), str(moisture_raw), str(SAMPLE_INTERVAL_MS))
    )

    status_code, _ = wifi.get(path, 4000)
    if status_code == 200:
        display.show(Image.HAPPY)
    else:
        display.show(Image.SAD)
        wifi.open_tcp(SERVER_IP, SERVER_PORT)

    sleep(SAMPLE_INTERVAL_MS)
