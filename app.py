
from argparse import ArgumentParser
from src.human_input import human_input
from src.server import start_server
from src.setup_handler import setup_mode, check_missing_vars


if __name__ == "__main__":
    parser = ArgumentParser(description="Redmine Task Management Agent")
    parser.add_argument(
        "--mode",
        choices=["cli", "server", "setup"],
        default="cli",
        help="실행 모드: cli (기본값), server, setup"
    )
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Setup 모드에서 Agent를 통한 대화형 설정 사용"
    )
    parser.add_argument(
        "user_input",
        nargs="?",
        help="CLI 모드에서 사용할 입력"
    )
    args = parser.parse_args()

    # 환경변수 검증
    missing = check_missing_vars()
    
    if args.mode == "setup":
        # Setup 모드
        setup_mode(interactive=args.interactive)
    elif missing and args.mode != "server":
        # 필수 환경변수 누락 시 Setup 안내
        print("\n⚠️ 필수 환경변수가 설정되지 않았습니다!")
        print("먼저 setup을 진행해주세요:\n")
        print("  python app.py --mode setup")
        print("  또는 Agent 기반 가이드:")
        print("  python app.py --mode setup --interactive\n")
    else:
        # 정상 실행
        if args.mode == "server":
            start_server()
        else:
            human_input(args.user_input)