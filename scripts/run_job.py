#!/usr/bin/env python3
"""
Agent 유틸리티 CLI

사용법:
  python3 scripts/run_job.py prompt "어떤 일감을 만들어줘"
  python3 scripts/run_job.py replay-created <issue_id>
  python3 scripts/run_job.py replay-created <issue_id> --via-http
"""
import argparse
import sys
import json
import time
import requests
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv
import os
load_dotenv()


def cmd_prompt(args):
    url = f"http://{args.host}:{args.port}/prompt"
    payload = {"prompt": args.message, "user_id": args.user}
    try:
        print(f"[client] {url}로 요청 중...")
        resp = requests.post(url, json=payload, timeout=300)
        resp.raise_for_status()
        result = resp.json()
        answer = result.get("response", "")
        status = result.get("status", "unknown")
        if status == "success":
            print(f"\n[Agent 응답]\n{answer}\n")
        else:
            print(f"\n[오류] {answer}\n")
            sys.exit(1)
    except requests.exceptions.ConnectionError:
        print(f"[오류] 서버 연결 실패. http://{args.host}:{args.port} 확인해주세요.")
        sys.exit(1)
    except requests.exceptions.Timeout:
        print("[오류] 요청 타임아웃 (300초 초과)")
        sys.exit(1)
    except requests.exceptions.RequestException as e:
        print(f"[오류] 요청 실패: {e}")
        sys.exit(1)
    except json.JSONDecodeError:
        print(f"[오류] 잘못된 JSON 응답: {resp.text}")
        sys.exit(1)


def _fetch_issue(issue_id: str) -> dict:
    redmine_url = os.getenv("REDMINE_URL", "").rstrip("/")
    api_key = os.getenv("REDMINE_API_KEY", "")
    if not redmine_url or not api_key:
        print("[오류] REDMINE_URL 또는 REDMINE_API_KEY 환경변수가 설정되지 않았습니다.")
        sys.exit(1)
    url = f"{redmine_url}/issues/{issue_id}.json"
    headers = {"X-Redmine-API-Key": api_key}
    print(f"[run_job] 이슈 #{issue_id} 데이터 조회 중... ({redmine_url})")
    resp = requests.get(url, headers=headers, timeout=10)
    resp.raise_for_status()
    return resp.json()["issue"]


def cmd_replay_created(args):
    issue = _fetch_issue(args.issue_id)
    subject = issue.get("subject", "")
    issue_data = {
        "description": issue.get("description") or "",
        "tracker":     issue.get("tracker", {}),
        "priority":    issue.get("priority", {}),
        "status":      issue.get("status", {}),
        "author":      issue.get("author", {}),
    }
    tracker_name = issue_data["tracker"].get("name", "미설정")
    priority_name = issue_data["priority"].get("name", "미설정")
    print(f'[run_job] 제목: "{subject}", 트래커: {tracker_name}, 우선순위: {priority_name}')

    if args.via_http:
        port = int(os.getenv("SERVER_PORT", "5000"))
        server_url = f"http://localhost:{port}/webhook/redmine"
        payload = {
            "payload": {
                "action": "opened",
                "issue": {"id": issue["id"], "subject": subject, **issue_data},
            }
        }
        print(f"[run_job] HTTP /webhook/redmine으로 전송 중... ({server_url})")
        t0 = time.monotonic()
        resp = requests.post(server_url, json=payload, timeout=30)
        resp.raise_for_status()
        elapsed = time.monotonic() - t0
        print(f"[run_job] 완료 ({elapsed:.1f}s) → {resp.json()}")
    else:
        from src.jobs import on_webhook_issue_created
        print(f"[run_job] on_webhook_issue_created #{args.issue_id} 실행 중...")
        t0 = time.monotonic()
        on_webhook_issue_created(str(args.issue_id), subject, issue_data)
        elapsed = time.monotonic() - t0
        print(f"[run_job] 완료 ({elapsed:.1f}s)")


def main():
    parser = argparse.ArgumentParser(description="Agent 유틸리티 CLI")
    sub = parser.add_subparsers(dest="command")

    p_prompt = sub.add_parser("prompt", help="Agent 서버에 메시지 전달")
    p_prompt.add_argument("message", help="전달할 메시지")
    p_prompt.add_argument("--user", default="cli_user", help="사용자 ID (기본: cli_user)")
    p_prompt.add_argument("--port", type=int, default=5000, help="서버 포트 (기본: 5000)")
    p_prompt.add_argument("--host", default="localhost", help="서버 호스트 (기본: localhost)")

    p_replay = sub.add_parser("replay-created", help="Redmine에서 실제 이슈 데이터를 조회해 issue_created 재처리")
    p_replay.add_argument("issue_id", help="재처리할 이슈 ID")
    p_replay.add_argument("--via-http", action="store_true",
                          help="직접 job 호출 대신 HTTP /webhook/redmine 엔드포인트 경유")

    args = parser.parse_args()

    if args.command == "prompt":
        cmd_prompt(args)
    elif args.command == "replay-created":
        cmd_replay_created(args)
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
