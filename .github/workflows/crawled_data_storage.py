import json
import os
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from dotenv import load_dotenv

# .env 파일에서 환경 변수 로드
load_dotenv()

# --- 사용자 설정 ---
# .env 파일에 한전 파워플래너 아이디와 비밀번호를 설정하세요
USERNAME = os.getenv("LOGIN_USER")
PASSWORD = os.getenv("LOGIN_PASS")
# --- --- --- ---

def get_kepco_data():
    """
    한전 파워플래너에 로그인하여 실시간 사용량 및 요금 정보를 가져옵니다.
    """
    # Selenium 옵션 설정 (헤드리스 모드)
    chrome_options = Options()
    chrome_options.add_argument("--headless=new")

    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--disable-software-rasterizer")

    chrome_options.add_argument("--remote-debugging-port=9222")
    chrome_options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36")

    # WebDriver 설정 (Selenium이 자동으로 드라이버를 관리합니다)
    driver = webdriver.Chrome(options=chrome_options)

    try:
        # 1. 로그인 페이지 접속
        driver.get("https://pp.kepco.co.kr/")

        # 2. 아이디/비밀번호 입력 및 로그인
        wait = WebDriverWait(driver, 20)
        wait.until(EC.presence_of_element_located((By.ID, "RSA_USER_ID"))).send_keys(USERNAME)
        driver.find_element(By.ID, "RSA_USER_PWD").send_keys(PASSWORD)
        # 자바스크립트로 강제 클릭하여 오버레이 우회
        login_button = wait.until(EC.presence_of_element_located((By.ID, "intro_btn_indi")))
        driver.execute_script("arguments[0].click();", login_button)

        # 3. 메인 페이지 로딩 대기 및 데이터 추출
        # 데이터가 로드될 때까지 대기 (텍스트가 비어있지 않을 때까지)
        wait.until(lambda d: d.find_element(By.ID, "F_AP_QT").text.strip() != "")
        wait.until(lambda d: d.find_element(By.ID, "PREDICT_TOT").text.strip() != "")
        wait.until(lambda d: d.find_element(By.ID, "TOTAL_CHARGE").text.strip() != "")
        wait.until(lambda d: d.find_element(By.ID, "PREDICT_TOTAL_CHARGE").text.strip() != "")

        # 데이터 안정성 확보를 위한 재시도 로직 추가
        max_retries = 5
        for i in range(max_retries):
            # 데이터 클리닝 (단위 및 쉼표 제거, 숫자로 변환)
            realtime_usage = float(driver.find_element(By.ID, "F_AP_QT").text.replace('kWh', '').strip())
            estimated_usage = float(driver.find_element(By.ID, "PREDICT_TOT").text.replace('kWh', '').strip())
            realtime_charge = int(driver.find_element(By.ID, "TOTAL_CHARGE").text.replace('원', '').replace(',', '').strip())
            estimated_charge = int(driver.find_element(By.ID, "PREDICT_TOTAL_CHARGE").text.replace('원', '').replace(',', '').strip())

            # 데이터 유효성 검사: 사용량이 다른데 요금이 같거나, 사용량은 같은데 요금이 다른 경우를 오류로 판단
            usage_same = (realtime_usage == estimated_usage)
            charge_same = (realtime_charge == estimated_charge)

            if usage_same == charge_same:
                # 데이터가 일관되면 루프 종료
                break
            
            # 마지막 재시도 전까지 새로고침 후 대기
            if i < max_retries - 1:
                driver.refresh()
                wait.until(lambda d: d.find_element(By.ID, "F_AP_QT").text.strip() != "")
                wait.until(lambda d: d.find_element(By.ID, "PREDICT_TOT").text.strip() != "")
                wait.until(lambda d: d.find_element(By.ID, "TOTAL_CHARGE").text.strip() != "")
                wait.until(lambda d: d.find_element(By.ID, "PREDICT_TOTAL_CHARGE").text.strip() != "")

        data = {
            "realtime_usage": realtime_usage,
            "estimated_usage": estimated_usage,
            "realtime_charge": realtime_charge,
            "estimated_charge": estimated_charge,
        }
        return data

    finally:
        # 4. 드라이버 종료
        driver.quit()

if __name__ == "__main__":
    if not USERNAME or not PASSWORD or USERNAME == "user" or PASSWORD == "password":
        print(json.dumps({"error": "Please set your KEPCO username and password in the .env file."}))
    else:
        scraped_data = get_kepco_data()
        print(json.dumps(scraped_data, ensure_ascii=False, separators=(',', ':')))
