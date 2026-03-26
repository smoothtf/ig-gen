"""
Instagram Account Creator
Refactored to match exactly with the working reference `creator.py`.
Uses curl_cffi strictly matching the reference's `akamai` fingerprint, 
cookie handling, and request sequence.
"""

import uuid
import secrets
import random
import string
import time
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Optional
from dataclasses import dataclass
from datetime import date, datetime

from curl_cffi import requests
import names
from faker import Faker
from colorama import init as colorama_init, Fore, Style

colorama_init(autoreset=True)
fake = Faker()

file_lock = threading.Lock()

# ─────────────────────────────────────────────────────────────
# ██  LOGGER
# ─────────────────────────────────────────────────────────────

class _IGFormatter(logging.Formatter):
    _FMT = {
        logging.DEBUG:    (Style.DIM   + Fore.WHITE,  "DBG"),
        logging.INFO:     (Fore.CYAN,                 "INF"),
        logging.WARNING:  (Fore.YELLOW,               "WRN"),
        logging.ERROR:    (Fore.RED,                  "ERR"),
        logging.CRITICAL: (Style.BRIGHT + Fore.RED,   "CRT"),
    }

    def format(self, record: logging.LogRecord) -> str:
        color, tag = self._FMT.get(record.levelno, ("", "???"))
        ts  = self.formatTime(record, "%H:%M:%S")
        msg = record.getMessage()

        if record.levelno >= logging.ERROR:
            msg = Fore.RED + msg
        elif record.levelno == logging.WARNING:
            msg = Fore.YELLOW + msg

        label = f"{color}[{tag}]{Style.RESET_ALL}"
        dim_ts = f"{Style.DIM}{ts}{Style.RESET_ALL}"
        thread_name = f"{Fore.MAGENTA}[{threading.current_thread().name}]{Style.RESET_ALL}"
        
        return f"{dim_ts} {thread_name} {label} {msg}{Style.RESET_ALL}"

_h = logging.StreamHandler()
_h.setFormatter(_IGFormatter())
logging.root.handlers = []
logging.root.addHandler(_h)
logging.root.setLevel(logging.INFO)
log = logging.getLogger("IG")

# ─────────────────────────────────────────────────────────────
# ██  CONSTANTS & DATA
# ─────────────────────────────────────────────────────────────

WEB_DIMENSIONS = ["1920x1080", "1440x900", "1366x768", "1280x800", "1280x720", "1600x900", "1024x768", "1920x1200"]

def random_mid(length: int = 54) -> str:
    return ''.join(random.choice(string.ascii_lowercase + string.digits) for _ in range(length))

def random_ig_did() -> str:
    return str(uuid.uuid4()).upper()

def make_session_id() -> str:
    token = secrets.token_hex(9)
    return ':'.join([token[i:i+6] for i in range(0, 18, 6)])

def random_birthday(min_age: int = 18, max_age: int = 40) -> dict:
    year  = random.randint(date.today().year - max_age, date.today().year - min_age)
    month = random.randint(1, 12)
    max_day = 31 if month in [1,3,5,7,8,10,12] else (30 if month in [4,6,9,11] else (29 if (year%4==0 and year%100!=0) or year%400==0 else 28))
    return {"day": str(random.randint(1, max_day)), "month": str(month), "year": str(year)}

def load_proxies(path: str = "proxies.txt"):
    try:
        return [l.strip() for l in open(path) if l.strip()]
    except Exception:
        return []

def format_proxy(raw: str) -> str:
    if raw.startswith(("http://", "https://", "socks5://", "socks4://")):
        return raw
    if "@" in raw:
        return f"http://{raw}"
    parts = raw.split(":")
    if len(parts) == 4:
        return f"http://{parts[2]}:{parts[3]}@{parts[0]}:{parts[1]}"
    return f"http://{raw}"

def generate_temp_email() -> str:
    user = ''.join(random.choices(string.ascii_lowercase + string.digits, k=10))
    return f"{user}@penis.larping.agency"

def read_instagram_code(addr: str, px: Optional[str] = None, timeout: int = 180, poll: int = 3) -> Optional[str]:
    import requests as _r
    log.info(f"Waiting for confirmation email for {addr}...")
    
    proxy_dict = None
    if px:
        px_fmt = format_proxy(px)
        proxy_dict = {"http": px_fmt, "https": px_fmt}
        
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            r = _r.get(
                f"https://api.cybertemp.xyz/getMail?email={addr}&limit=50",
                headers={"X-API-KEY": "tk_685a47df172e475b5c71acb194e9a7bb00a539ca99ea97aae35159336efb150a"},
                proxies=proxy_dict,
                timeout=10,
            )
            data  = r.json()
            mails = data.get("emails", []) if isinstance(data, dict) else data
            
            if not mails:
                pass # inbox empty
                
            for m in mails:
                blob = str(m)
                import re
                hit = re.search(r'\b(\d{6})\b', blob)
                if hit:
                    return hit.group(1)
        except Exception as e:
            # log.debug(f"Email check err: {e}")
            pass
        time.sleep(poll)
    return None

# ─────────────────────────────────────────────────────────────
# ██  CREDENTIALS
# ─────────────────────────────────────────────────────────────

@dataclass
class AccountCredentials:
    username: str
    password: str
    email: str

    def __str__(self):
        return (
            f"  {'Username':<10}: {Fore.GREEN}{self.username}{Style.RESET_ALL}\n"
            f"  {'Password':<10}: {self.password}\n"
            f"  {'Email':<10}: {self.email}"
        )

    def to_line(self) -> str:
        return f"{self.username}:{self.email}:{self.password}"


# ─────────────────────────────────────────────────────────────
# ██  MAIN CREATOR (1:1 with reference creator.py)
# ─────────────────────────────────────────────────────────────

class InstagramSession:
    def __init__(self, proxy_list=None):
        self.wd = random.choice(WEB_DIMENSIONS)
        
        # Exact impersonate and extra_fp from reference generator
        self.session = requests.Session(
            impersonate=None,
            akamai="1:65536;2:0;4:131072;6:262144|8290305|0|m,s,a,p",
            extra_fp={
                "tls_signature_algorithms": [
                    "ecdsa_secp256r1_sha256",
                    "rsa_pss_rsae_sha256",
                    "rsa_pkcs1_sha256",
                    "ecdsa_secp384r1_sha384",
                    "rsa_pss_rsae_sha384",
                    "rsa_pkcs1_sha384",
                    "rsa_pss_rsae_sha512",
                    "rsa_pkcs1_sha512",
                ]
            },
        )

        self.proxy_raw = None
        if proxy_list:
            self.proxy_raw = random.choice(proxy_list)
            px = format_proxy(self.proxy_raw)
            self.session.proxies = {"http": px, "https": px}
            log.info(f"Proxy via {self.proxy_raw}")
        else:
            log.info("No proxy being used")

        self.get_cookies()
        self.client_id = random_mid()
        self.ig_did = random_ig_did()
        self.apply_headers()
        self.session.cookies.set("mid", self.client_id, domain=".instagram.com")
        self.session.cookies.set("ig_did", self.ig_did, domain=".instagram.com")

        log.info(f"mid={self.client_id[:12]}…  ig_did={self.ig_did[:8]}…")

    def get_cookies(self):
        self.session.headers = {
            "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
            "accept-language": "en-US,en;q=0.9",
            "cache-control": "no-cache",
            "dpr": "1",
            "pragma": "no-cache",
            "priority": "u=0, i",
            "sec-ch-prefers-color-scheme": "dark",
            "sec-ch-ua": '"Google Chrome";v="131", "Chromium";v="131", "Not_A Brand";v="24"',
            "sec-ch-ua-full-version-list": '"Google Chrome";v="131.0.6778.265", "Chromium";v="131.0.6778.265", "Not_A Brand";v="24.0.0.0"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"',
            "sec-ch-ua-platform-version": '"15.0.0"',
            "sec-fetch-dest": "document",
            "sec-fetch-mode": "navigate",
            "sec-fetch-site": "same-origin",
            "sec-fetch-user": "?1",
            "upgrade-insecure-requests": "1",
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "viewport-width": self.wd.split("x")[0],
        }

        # First homepage visit
        self.session.get("https://www.instagram.com/")
        time.sleep(2.5)
        self.session.get("https://www.instagram.com/api/v1/web/login_page/")

    def apply_headers(self):
        cookie_header = "; ".join([f"{k}={v}" for k, v in self.session.cookies.items()])
        csrf = self.session.cookies.get("csrftoken", "")
        self.session.headers = {
            "accept": "*/*",
            "accept-language": "en-US,en;q=0.9",
            "cache-control": "no-cache",
            "cookie": cookie_header,
            "pragma": "no-cache",
            "priority": "u=1, i",
            "referer": "https://www.instagram.com/accounts/emailsignup/",
            "sec-ch-prefers-color-scheme": "dark",
            "sec-ch-ua": '"Google Chrome";v="131", "Chromium";v="131", "Not_A Brand";v="24"',
            "sec-ch-ua-full-version-list": '"Google Chrome";v="131.0.6778.265", "Chromium";v="131.0.6778.265", "Not_A Brand";v="24.0.0.0"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"',
            "sec-ch-ua-platform-version": '"15.0.0"',
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-origin",
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "x-asbd-id": "129477",
            "x-csrftoken": csrf,
            "x-ig-app-id": "936619743392459",
            "x-ig-www-claim": "0",
            "x-kl-kfa-ajax-request": "Ajax_Request",
            "x-requested-with": "XMLHttpRequest",
            "x-web-device-id": self.ig_did,
            "x-web-session-id": make_session_id(),
        }

    def create_account_attempt(self, email: str, email_password: str):
        firstname = names.get_first_name()
        full_name = fake.name()
        nickname = (full_name.replace(" ", "").lower() + str(random.randint(100000, 999999)))[:30]

        data = {
            "enc_password": f"#PWD_INSTAGRAM_BROWSER:0:{int(datetime.now().timestamp())}:{email_password}",
            "email": email,
            "first_name": firstname,
            "username": nickname,
            "opt_into_one_tap": "false",
            "seamless_login_enabled": "1",
            "use_new_suggested_user_name": "false",
            "client_id": self.client_id,
        }

        resp = self.session.post(
            "https://www.instagram.com/api/v1/web/accounts/web_create_ajax/attempt/",
            data=data,
        )
        return {
            "ig_response": resp.json() if resp.text else {"status": "fail"},
            "nickname": nickname,
        }

    def check_age_eligibility(self):
        bday_data = random_birthday()
        resp = self.session.post(
            "https://www.instagram.com/api/v1/web/consent/check_age_eligibility/",
            data=bday_data,
        )
        try:
            return resp.json(), bday_data
        except:
            return {}, bday_data

    def send_verify_email(self, email: str):
        data = {"device_id": self.client_id, "email": email}
        resp = self.session.post(
            "https://www.instagram.com/api/v1/accounts/send_verify_email/",
            data=data,
        )
        try:
            return resp.json()
        except:
            return {}

    def confirm_email_code(self, email: str, mail_code: str):
        data = {"code": mail_code, "device_id": self.client_id, "email": email}
        resp = self.session.post(
            "https://www.instagram.com/api/v1/accounts/check_confirmation_code/",
            data=data,
        )
        try:
            rj = resp.json()
            if resp.status_code == 200 and "signup_code" in rj:
                return {"status": "success", "signup_code": rj["signup_code"]}
            return {"status": "fail", "response": rj}
        except:
            return {"status": "fail"}

    def finalize_signup(self, email, email_password, nickname, bday, bmonth, byear, signup_code, extra_session_id):
        # Re-apply proxy if dropped
        if self.proxy_raw:
            px = format_proxy(self.proxy_raw)
            self.session.proxies = {"http": px, "https": px}

        data = {
            "enc_password": f"#PWD_INSTAGRAM_BROWSER:0:{int(datetime.now().timestamp())}:{email_password}",
            "day": bday,
            "email": email,
            "first_name": nickname,
            "month": bmonth,
            "username": nickname,
            "year": byear,
            "client_id": self.client_id,
            "seamless_login_enabled": "1",
            "tos_version": "row",
            "force_sign_up_code": signup_code,
            "extra_session_id": extra_session_id,
        }

        headers = {
            "x-csrftoken": self.session.cookies.get("csrftoken", ""),
        }

        try:
            resp = self.session.post(
                "https://www.instagram.com/api/v1/web/accounts/web_create_ajax/",
                data=data,
                headers=headers,
                timeout=30
            )
            
            # Print clean proxy error
            if "has been flagged as an open proxy" in resp.text:
                log.error(f"{Fore.RED}IP Blacklisted:{Style.RESET_ALL} The proxy IP has been flagged by Instagram as an open proxy.")
                return {"status": "fail", "reason": "flagged_proxy"}
                
            log.info(f"Finalize: {resp.status_code} {resp.text[:200]}")
        except Exception as e:
            log.error(f"Final signup request failed: {e}")
            return {"status": "fail", "error": str(e)}

        if '"account_created":true' in resp.text:
            return {"status": "success", "username": nickname, "email": email}
        
        try:
            rj_err = resp.json().get('errors', {}).get('ip', [])
            if rj_err:
                log.error(f"IP Error: {rj_err[0]}")
                return {"status": "fail", "reason": "flagged_proxy"}
        except:
            pass
            
        return {"status": "fail"}


def run_creation(proxies: list) -> Optional[AccountCredentials]:
    email = generate_temp_email()
    email_password = f"Ig@{random.randint(10000, 99999)}!"

    log.info(f"Generated Email: {email}")

    ig = InstagramSession(proxy_list=proxies)
    
    log.info("Attempting pre-registration...")
    attempt = ig.create_account_attempt(email, email_password)

    if attempt["ig_response"].get("status") != "fail":
        log.info("Checking age eligibility...")
        age_resp, bday_data = ig.check_age_eligibility()
        
        log.info("Sending verification email...")
        ig.send_verify_email(email)
        
        # Wait for OTP
        mail_code = read_instagram_code(email, px=ig.proxy_raw)
        if not mail_code:
            log.error(f"Failed to get OTP for {email} (Either inbox empty or proxy flagged)")
            return None
            
        log.info(f"Received code: {Fore.GREEN}{mail_code}{Style.RESET_ALL}")
        
        log.info("Confirming email code...")
        confirmation = ig.confirm_email_code(email, mail_code)

        if confirmation["status"] == "success":
            signup_code = confirmation["signup_code"]
            extra_session_id = make_session_id()

            log.info("Finalizing signup...")
            finalize = ig.finalize_signup(
                email=email,
                email_password=email_password,
                nickname=attempt["nickname"],
                bday=bday_data["day"],
                bmonth=bday_data["month"],
                byear=bday_data["year"],
                signup_code=signup_code,
                extra_session_id=extra_session_id,
            )
            
            if finalize["status"] == "success":
                log.info(f"{Fore.GREEN}Account created successfully!{Style.RESET_ALL}")
                return AccountCredentials(
                    username=attempt["nickname"],
                    password=email_password,
                    email=email
                )
            else:
                if finalize.get("reason") == "flagged_proxy":
                    return finalize
                log.error(f"Final signup failed: {finalize}")
        else:
            log.error(f"Email confirmation failed: {confirmation}")
    else:
        log.error(f"Account attempt failed: {attempt['ig_response']}")
        
    return None

def _banner():
    lines = [
        f"{Fore.MAGENTA}{'-'*54}",
        f"  {Fore.CYAN}Instagram Account Generator",
        f"  {Style.DIM}curl_cffi (Reference Match) · Multithreaded",
        f"{Fore.MAGENTA}{'-'*54}{Style.RESET_ALL}",
    ]
    print('\n'.join(lines))

def worker_loop(proxies):
    while True:
        try:
            cred_resp = run_creation(proxies)
            if isinstance(cred_resp, AccountCredentials):
                cred = cred_resp
                print(f"\n{Fore.GREEN}{'-'*54}")
                print(f"  +  ACCOUNT CREATED")
                print(f"{'-'*54}{Style.RESET_ALL}")
                print(cred)
                print()

                with file_lock:
                    fname = f"instagram_{cred.username}.txt"
                    with open(fname, "w", encoding="utf-8") as f:
                        f.write(str(cred))
                    
                    with open("accounts.txt", "a", encoding="utf-8") as f:
                        f.write(cred.to_line() + "\n")
                    
                log.info(f"Saved -> {fname} + accounts.txt")
            else:
                if cred_resp and cred_resp.get('reason') == 'flagged_proxy':
                    log.error("Flagged proxy IP — bypassing retry, trying next proxy...")
                    # force loop continue to pick new proxy from next worker run
                    continue
                else:
                    log.error("Account creation failed, retrying...")
                
        except Exception as e:
            log.error(f"Thread crashed: {e}")
            
        time.sleep(1.5)

def main():
    _banner()
    proxies = load_proxies("proxies.txt")
    
    threads_input = input(f"{Fore.YELLOW}[?] Enter number of threads to run: {Style.RESET_ALL}").strip()
    threads = int(threads_input) if threads_input.isdigit() and int(threads_input) > 0 else 1
    
    log.info(f"Starting {threads} threads... ({len(proxies)} proxies loaded)")
    
    with ThreadPoolExecutor(max_workers=threads, thread_name_prefix="T") as executor:
        for _ in range(threads):
            executor.submit(worker_loop, proxies)
            time.sleep(0.5) # stagger startups

if __name__ == "__main__":
    main()
