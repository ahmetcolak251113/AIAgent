# main.py
import sys
import os
import time
import re
from google import genai
from google.genai import types
from dotenv import load_dotenv

# Araç şemaları
from functions.get_files_info import schema_get_files_info
from functions.get_file_content import schema_get_file_content
from functions.run_python import schema_run_python_file
from functions.write_file import schema_write_file

# Dispatcher (gerçek fonksiyonları çağırır ve çıktıyı tool response olarak döner)
from functions.dispatcher import call_function


def _extract_retry_delay_seconds(error_text: str, default_sec: int = 10) -> int:
    """429 hatasındaki retryDelay süresini yakalamaya çalışır."""
    m = re.search(r'"retryDelay"\s*:\s*"(\d+)s"', error_text)
    return int(m.group(1)) if m else default_sec


def main():
    # System prompt (araç kullanım kuralları)
    system_prompt = """
You are a helpful AI coding agent.

CRITICAL BEHAVIOR:
- When the user asks about the codebase or how something works, you MUST use tools before answering.
- Do NOT ask the user to provide file paths. Assume the working directory is ./calculator.
- Prefer calling a tool over answering in plain text when a tool fits.
- You must perform at least one function call before producing a final text answer.

Available operations (choose exactly one per step):
- List files and directories  -> get_files_info({'directory': '<rel path or "." >'})
- Read file contents          -> get_file_content({'file_path': '<rel path>'})
- Execute Python files        -> run_python_file({'file_path': '<rel path>', 'args': [<optional strings>]})
- Write or overwrite files    -> write_file({'file_path': '<rel path>', 'content': '<string>'})

DEFAULT WORKFLOW for questions like "how does the calculator render results to the console?":
1) Call get_files_info with directory="." (root of the working directory).
2) Call get_files_info with directory="pkg".
3) Call get_file_content with file_path="pkg/render.py".
4) Optionally, call get_file_content with file_path="main.py" if needed.
After inspecting files, provide a final text answer that explains the behavior.

Rules & defaults:
- All paths are RELATIVE to the working directory; the working directory is injected by the host (you never pass it).
- If the user says “run tests” or “run tests.py”, CALL run_python_file with file_path="tests.py" and args=[].
- If the user asks to “read <file>”, CALL get_file_content with that file_path.
- If the user asks to “write <content> to <file>”, CALL write_file with file_path and content as given.
- If the user asks “what files are in …”, CALL get_files_info with that directory (use "." for root).
"""

    load_dotenv()

    # CLI argümanları
    argv = sys.argv[1:]
    verbose = False
    args = []
    for a in argv:
        if a == "--verbose":
            verbose = True
        else:
            args.append(a)

    if not args:
        print("Please provide a prompt.")
        print('Usage: uv run main.py "your prompt here" [--verbose]')
        sys.exit(1)

    user_prompt = " ".join(args).strip()

    # API anahtarı ve client
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY not found. Check your .env file.")
    client = genai.Client(api_key=api_key)

    # Tools (tüm şemalar)
    available_functions = types.Tool(
        function_declarations=[
            schema_get_files_info,
            schema_get_file_content,
            schema_run_python_file,
            schema_write_file,
        ]
    )

    # İlk kullanıcı mesajı
    try:
        parts = [types.Part.from_text(text=user_prompt)]
    except AttributeError:
        parts = [types.Part(text=user_prompt)]
    messages = [types.Content(role="user", parts=parts)]

    # Çok-adımlı döngü (max 20)
    max_attempts = 3
    for step in range(20):
        response = None

        # 429 oran limitine karşı basit retry
        for attempt in range(1, max_attempts + 1):
            try:
                response = client.models.generate_content(
                    model="gemini-2.0-flash-001",
                    contents=messages,
                    config=types.GenerateContentConfig(
                        tools=[available_functions],
                        system_instruction=system_prompt,
                    ),
                )
                break  # başarılı -> iç retry döngüsünden çık
            except Exception as e:
                txt = str(e)
                if "RESOURCE_EXHAUSTED" in txt or "429" in txt:
                    delay = _extract_retry_delay_seconds(txt, default_sec=10)
                    if verbose:
                        print(f"Rate limited; retrying in ~{delay}s (attempt {attempt}/{max_attempts})")
                    time.sleep(delay)
                    continue
                # Diğer hatalar veya son deneme: yaz ve bitir
                print(f"Error: {e}")
                response = None
                break

        if response is None:
            # generate_content hiç başarıyla dönemediyse, dış döngüyü sonlandır
            break

        # (İsteğe bağlı) verbose token bilgisi
        if verbose:
            usage = getattr(response, "usage_metadata", None)
            ptoks = getattr(usage, "prompt_token_count", 0) if usage else 0
            rtoks = getattr(usage, "candidates_token_count", 0) if usage else 0
            print(f"Prompt tokens: {ptoks}")
            print(f"Response tokens: {rtoks}")

        # 3) Modelin aday içeriklerini konuşmaya ekle
        for cand in getattr(response, "candidates", []) or []:
            if getattr(cand, "content", None):
                messages.append(cand.content)

        # 4) Function call(lar) varsa gerçekten çalıştır ve sonucu konuşmaya geri besle
        if getattr(response, "function_calls", None):
            for fc in response.function_calls:
                function_call_result = call_function(fc, verbose=verbose)

                # Güvenlik: beklenen payload var mı?
                try:
                    payload = function_call_result.parts[0].function_response.response
                except Exception:
                    raise RuntimeError("Tool response missing function_response.response")

                # Tool çıktısını user rolüyle geri enjekte et (ödev talebi)
                messages.append(
                    types.Content(
                        role="user",
                        parts=function_call_result.parts,
                    )
                )

                # Verbose ise sonucu göster
                if verbose:
                    print(f"-> {payload}")

        # 5) Final metin döndüyse yazdır ve bitir
        if getattr(response, "text", None):
            print("Final response:")
            print(response.text)
            break

        # (Nazikçe RPM'i düşürelim)
        time.sleep(0.3)

    else:
        # Döngü break edilmeden bitti
        print("Error: Reached max steps without a final response.")


if __name__ == "__main__":
    main()
