from argparse import ArgumentParser
from src.human_input import human_input
from src.server import start_server


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--mode", choices=["cli", "server"], default="cli")
    parser.add_argument("user_input", nargs="?", help="User input for CLI mode")
    args = parser.parse_args()

    if args.mode == "server":
        start_server()
    else:
        human_input(args.user_input)

