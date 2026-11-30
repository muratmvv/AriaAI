import subprocess
import psutil
import json
import os
import platform
import shutil
import requests
import webbrowser
import tempfile
import sys
import re
from duckduckgo_search import DDGS

# Tehlikeli/yıkıcı kabuk komutlarını engellemek için temel kalıplar
BLOCKED_COMMAND_PATTERNS = [
    r"\brm\s+-rf\s+/\s*$",
    r"\brm\s+-rf\s+~/?\s*$",
    r"\brm\s+-rf\s+\*\s*$",
    r"\bmkfs\b",
    r"\bdd\s+if=",
    r":\(\)\s*\{\s*:\|\:&\s*\}\s*;",
    r"\bshutdown\b",
    r"\breboot\b",
    r"\bhalt\b",
    r"\bformat-volume\b",
    r"\bremove-item\b.*-recurse.*-force.*c:\\",
]

# Kritik sistem dizinlerine izinsiz yazmayı engellemek için ön ekler
PROTECTED_WRITE_PREFIXES = (
    "/System",
    "/usr",
    "/bin",
    "/sbin",
    "/etc",
    "/var/root",
    "C:\\Windows",
    "C:\\Program Files",
    "C:\\Program Files (x86)",
)


def _is_blocked_command(command: str) -> bool:
    normalized = " ".join(command.strip().lower().split())
    return any(re.search(pattern, normalized) for pattern in BLOCKED_COMMAND_PATTERNS)


def _is_protected_write_path(filepath: str) -> bool:
    abs_path = os.path.abspath(filepath)
    if os.name == "nt":
        abs_lower = abs_path.lower()
        return any(abs_path.startswith(p) or abs_lower.startswith(p.lower()) for p in PROTECTED_WRITE_PREFIXES)
    # macOS'ta /usr/local ve /opt/homebrew geliştirme için açık kalsın, diğer sistem yollarını koru
    if abs_path.startswith(("/usr/local", "/opt/homebrew")):
        return False
    return any(abs_path.startswith(p) for p in PROTECTED_WRITE_PREFIXES if not p.startswith("C:\\"))


def execute_powershell(command: str) -> str:
    """Sistem kabuğunda (Windows'ta PowerShell, macOS/Linux'ta sh/zsh) komut çalıştırır ve çıktısını döndürür."""
    if not command or not command.strip():
        return "Hata: Boş komut çalıştırılamaz."
    if _is_blocked_command(command):
        return "Güvenlik Uyarısı: Potansiyel olarak yıkıcı veya sistem seviyesinde riskli komut engellendi."

    try:
        if os.name == "nt":
            cmd = ["powershell", "-NoProfile", "-NonInteractive", "-Command", command]
        else:
            shell_bin = shutil.which("zsh") or shutil.which("bash") or "/bin/sh"
            cmd = [shell_bin, "-c", command]

        res = subprocess.run(
            cmd,
            capture_output=True, text=True, timeout=60, encoding='utf-8', errors='ignore'
        )
        if res.returncode == 0:
            out = res.stdout.strip()
            if len(out) > 15000:
                out = out[:15000] + "\n...[Çıktı kırpıldı]"
            return out if out else "İşlem başarıyla tamamlandı (Çıktı yok)."
        else:
            err = res.stderr.strip() or res.stdout.strip()
            return f"Hata Çıktısı (Exit Code {res.returncode}): {err[:4000]}"
    except subprocess.TimeoutExpired:
        return "Hata: Komut zaman aşımına uğradı (60s limit)."
    except Exception as e:
        return f"Beklenmeyen Hata: {str(e)}"


def execute_python_code(code: str) -> str:
    """Aria'nın çalışma anında karmaşık görevler için kendi Python kodunu yazıp (veri analizi, api çağrıları, algoritma) çalıştırmasını sağlar."""
    if not code or not code.strip():
        return "Hata: Çalıştırılacak Python kodu boş olamaz."

    temp_filepath = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, encoding='utf-8', errors='ignore') as temp_file:
            temp_file.write(code)
            temp_filepath = temp_file.name

        res = subprocess.run(
            [sys.executable, temp_filepath],
            capture_output=True, text=True, timeout=60, encoding='utf-8', errors='ignore'
        )

        if res.returncode == 0:
            out = res.stdout.strip()
            if len(out) > 15000:
                out = out[:15000] + "\n...[Çıktı kırpıldı]"
            return out if out else "Python kodu başarıyla çalıştı (Çıktı yok)."
        else:
            err = res.stderr.strip() or res.stdout.strip()
            return f"Kod Hata Verdi: {err[:4000]}"
    except subprocess.TimeoutExpired:
        return "Hata: Python kodu zaman aşımına uğradı (60s limit)."
    except Exception as e:
        return f"Python Yürütme Hatası: {str(e)}"
    finally:
        if temp_filepath and os.path.exists(temp_filepath):
            try:
                os.remove(temp_filepath)
            except OSError:
                pass


def get_system_status() -> str:
    """Anlık CPU, RAM, Disk kullanımını döndürür."""
    disk_path = 'C:\\' if os.name == 'nt' else '/'
    disk_usage = psutil.disk_usage(disk_path)
    vm = psutil.virtual_memory()
    return json.dumps({
        "os": platform.system(),
        "cpu_percent": psutil.cpu_percent(interval=0.5),
        "ram_gb_used": round(vm.used / (1024**3), 2),
        "ram_gb_total": round(vm.total / (1024**3), 2),
        "ram_percent": round(vm.percent, 1),
        "disk_free_gb": round(disk_usage.free / (1024**3), 2),
        "disk_c_free_gb": round(disk_usage.free / (1024**3), 2) if os.name == 'nt' else None
    })


def read_file_content(filepath: str) -> str:
    """Belirtilen dosyanın içeriğini okur."""
    try:
        if not os.path.exists(filepath):
            return f"Dosya okuma hatası: '{filepath}' bulunamadı."
        if os.path.isdir(filepath):
            return f"Dosya okuma hatası: '{filepath}' bir dizin, dosya değil."
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
            return content[:20000] + ("\n...[İçerik kırpıldı]" if len(content) > 20000 else "")
    except Exception as e:
        return f"Dosya okuma hatası: {e}"


def write_to_file(filepath: str, content: str) -> str:
    """Belirtilen dosyaya içerik yazar (yoksa oluşturur, varsa üzerine yazar)."""
    if _is_protected_write_path(filepath):
        return f"Güvenlik Uyarısı: '{filepath}' kritik bir sistem yolu olduğu için yazma engellendi."
    try:
        parent_dir = os.path.dirname(os.path.abspath(filepath))
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        with open(filepath, 'w', encoding='utf-8', errors='ignore') as f:
            f.write(content)
        return f"'{filepath}' dosyasına başarıyla yazıldı."
    except Exception as e:
        return f"Dosya yazma hatası: {e}"


def internet_search(query: str) -> str:
    """İnternette güncel bilgi arar."""
    if not query or not query.strip():
        return "Arama motoru hatası: Arama sorgusu boş olamaz."
    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(query.strip(), max_results=4))
        return json.dumps(results, ensure_ascii=False) if results else "Sonuç bulunamadı."
    except Exception as e:
        return f"Arama motoru hatası: {e}"


def open_url(url: str) -> str:
    """Varsayılan tarayıcıda bir bağlantıyı açar."""
    cleaned_url = (url or "").strip()
    if not cleaned_url.startswith(("http://", "https://")):
        return "URL açma hatası: Yalnızca http:// veya https:// bağlantıları açılabilir."
    try:
        webbrowser.open(cleaned_url)
        return f"Tarayıcıda açıldı: {cleaned_url}"
    except Exception as e:
        return f"URL açma hatası: {e}"


TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "execute_powershell",
            "description": "Sistem kabuğu komutlarını çalıştırır. (Dizin listeleme, dosya taşıma, servis kontrolü, ping, curl, ağ ayarları vb. HER ŞEY için kullan).",
            "parameters": {"type": "object", "properties": {"command": {"type": "string", "description": "Çalıştırılacak tam kabuk komutu"}}, "required": ["command"]}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "execute_python_code",
            "description": "Kendin yazacağın karmaşık Python kodlarını sistemde çalıştırır. Matematiksel hesaplamalar, veri işleme, API çağrıları veya çok adımlı mantıksal işlemler için kod üretip burada çalıştır.",
            "parameters": {"type": "object", "properties": {"code": {"type": "string", "description": "Çalıştırılacak Python kodunun tam içeriği"}}, "required": ["code"]}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_system_status",
            "description": "Bilgisayarın donanım durumunu (CPU, RAM, Disk) kontrol eder.",
            "parameters": {"type": "object", "properties": {}}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "read_file_content",
            "description": "Bir dosyanın (kod, log, txt) içeriğini okur. Kod hatalarını bulmak veya projeleri incelemek için kullan.",
            "parameters": {"type": "object", "properties": {"filepath": {"type": "string", "description": "Dosyanın tam disk yolu"}}, "required": ["filepath"]}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "write_to_file",
            "description": "Yeni bir dosya oluşturur veya mevcut dosyayı günceller. Kod projesi başlatırken veya düzeltirken kullan.",
            "parameters": {"type": "object", "properties": {"filepath": {"type": "string"}, "content": {"type": "string"}}, "required": ["filepath", "content"]}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "internet_search",
            "description": "İnternette güncel bilgileri, haberleri veya kodlama sorunlarının çözümlerini arar.",
            "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "open_url",
            "description": "Varsayılan tarayıcıda bir bağlantıyı açar.",
            "parameters": {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]}
        }
    }
]

TOOL_MAP = {
    "execute_powershell": execute_powershell,
    "execute_python_code": execute_python_code,
    "get_system_status": get_system_status,
    "read_file_content": read_file_content,
    "write_to_file": write_to_file,
    "internet_search": internet_search,
    "open_url": open_url
}
