
from src.docker_runner import run_tests


if __name__ == "__main__":
    result = run_tests()

    print("Tests passed:", result["passed"])
    print("\nTest output:\n")
    print(result["output"])
