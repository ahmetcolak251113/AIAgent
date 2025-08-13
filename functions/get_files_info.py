# functions/get_files_info.py

import os  # Standard library for path operations  # Yol işlemleri için standart kütüphane
from google.genai import types

def get_files_info(working_directory, directory="."):  # Tool-call function signature  # Araç fonksiyonunun imzası
    """
    Return a string listing the contents of `directory` (relative to `working_directory`).  # Açıklama: çalışma klasörü içinde, verilen dizinin içeriğini string döndürür
    Always returns a string, and prefixes error messages with 'Error:'.                     # Her zaman string döndürür, hata mesajları 'Error:' ile başlar
    """  # Docstring  # Fonksiyon açıklaması
    try:  # Guard: catch any unexpected stdlib errors  # Beklenmeyen hataları yakalamak için try bloğu
        # Normalize the working directory to an absolute path  # Çalışma klasörünü mutlak yola çevir
        
        abs_working = os.path.abspath(working_directory)  # e.g., /home/user/project/calculator  # Ör: /home/user/project/calculator

        # Build the target path: directory is treated as *relative* to working_directory  # Hedef yolu kur: directory parametresi çalışma klasörüne göre *göreli*
        target_path = os.path.join(abs_working, directory)  # Join safely (handles slashes)  # Güvenli biçimde birleştir (slash farklarını yönetir)

        # Resolve the absolute path of the target to avoid ../ tricks  # ../ gibi kaçışları engellemek için hedefi mutlak yola çevir
        abs_target = os.path.abspath(target_path)  # Canonical absolute path  # Kanonik mutlak yol

        # Ensure abs_target stays within abs_working boundaries  # Hedef yolun çalışma klasörü sınırları içinde kaldığından emin ol
        if os.path.commonpath([abs_working, abs_target]) != abs_working:  # Boundary check  # Sınır kontrolü
            return f'Error: Cannot list "{directory}" as it is outside the permitted working directory'  # Dışarıdaysa hata döndür  # Dışarıdaysa hata

        # Validate that the resolved path is a directory  # Hedef yolun bir dizin olduğundan emin ol
        if not os.path.isdir(abs_target):  # Not a directory?  # Dizin değil mi?
            return f'Error: "{directory}" is not a directory'  # Required error format  # İstenen hata formatı

        # List entries in the directory  # Dizin içeriğini listele
        try:
            entries = sorted(os.listdir(abs_target))  # Names only, sorted for consistency  # Sadece adlar, tutarlılık için sıralı
        except Exception as e:  # If listing fails, convert to error string  # Listeleme başarısızsa hata stringine çevir
            return f"Error: {e}"  # Prefix with 'Error:'  # 'Error:' öneki

        # Build lines describing each entry  # Her bir öğe için bilgilendirici satırlar oluştur
        lines = []  # Collected lines  # Satırları topla
        for name in entries:  # Iterate directory entries  # Dizin girdilerini gez
            entry_path = os.path.join(abs_target, name)  # Full path for the entry  # Girdinin tam yolu
            is_dir = os.path.isdir(entry_path)  # Directory flag  # Dizin mi?
            try:
                size_bytes = os.path.getsize(entry_path)  # File size in bytes  # Bayt cinsinden boyut
            except Exception as e:  # If stat fails for a single entry  # Tek bir girdi için boyut alma hatası
                return f"Error: {e}"  # Convert to error string  # Hata stringi döndür

            # Format exactly as requested (leading space + dash)  # İstenen biçimde formatla (başta boşluk + tire)
            lines.append(f" - {name}: file_size={size_bytes} bytes, is_dir={is_dir}")  # Example line  # Örnek satır

        # Join all lines into the final string  # Tüm satırları tek stringte birleştir
        return "\n".join(lines)  # Newline-separated listing  # Satır satır çıktı

    except Exception as e:  # Any unexpected error falls back here  # Beklenmeyen tüm hatalar burada yakalanır
        return f"Error: {e}"  # Always return a string with 'Error:'  # Daima 'Error:' ile başlayan string döndür

schema_get_files_info = types.FunctionDeclaration(
    name="get_files_info",
    description="Lists files in the specified directory along with their sizes, constrained to the working directory.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "directory": types.Schema(
                type=types.Type.STRING,
                description="The directory to list files from, relative to the working directory. If not provided, lists files in the working directory itself.",
            ),
        },
    ),
)

