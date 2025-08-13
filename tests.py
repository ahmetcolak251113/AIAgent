# tests.py
from functions.run_python import run_python_file

def show(title: str, result: str) -> None:
    print(title)
    print(result)
    print()  # blank line between cases

def main():
    show(
        'run_python_file("calculator", "main.py")',
        run_python_file("calculator", "main.py"),
    )

    show(
        'run_python_file("calculator", "main.py", ["3 + 5"])',
        run_python_file("calculator", "main.py", ["3 + 5"]),
    )

    show(
        'run_python_file("calculator", "tests.py")',
        run_python_file("calculator", "tests.py"),
    )

    show(
        'run_python_file("calculator", "../main.py")',
        run_python_file("calculator", "../main.py"),
    )

    show(
        'run_python_file("calculator", "nonexistent.py")',
        run_python_file("calculator", "nonexistent.py"),
    )

if __name__ == "__main__":
    main()
