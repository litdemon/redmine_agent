import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# 필수 및 선택적 환경변수 정의
REQUIRED_VARS = {
    "LLM_PROVIDER": "LLM 공급자 (google/anthropic)",
    "LLM_MODEL": "LLM 모델명",
}

PROVIDER_VARS = {
    "google": {
        "GEMINI_API_KEY": "Google Gemini API 키"
    },
    "anthropic": {
        "ANTHROPIC_API_KEY": "Anthropic API 키"
    }
}

REDMINE_VARS = {
    "REDMINE_URL": "Redmine 서버 URL",
    "REDMINE_API_KEY": "Redmine API 키",
}

def check_missing_vars():
    """누락된 환경변수 확인"""
    missing = {}
    
    # 기본 필수 변수 체크
    for var, desc in REQUIRED_VARS.items():
        if not os.getenv(var):
            missing[var] = desc
    
    # LLM 공급자별 변수 체크
    provider = os.getenv("LLM_PROVIDER", "").lower()
    if provider in PROVIDER_VARS:
        for var, desc in PROVIDER_VARS[provider].items():
            if not os.getenv(var):
                missing[var] = desc
    
    # Redmine 변수 체크
    for var, desc in REDMINE_VARS.items():
        if not os.getenv(var):
            missing[var] = desc
    
    return missing

def has_llm_config():
    """LLM 설정이 있는지 확인"""
    provider = os.getenv("LLM_PROVIDER", "").lower()
    if not provider or provider not in PROVIDER_VARS:
        return False
    
    api_keys = list(PROVIDER_VARS[provider].keys())
    api_key = os.getenv(api_keys[0]) if api_keys else None
    return bool(api_key)

def print_rule_based_guide():
    """규칙 기반 가이드 출력"""
    print("\n" + "="*70)
    print("🚀 Redmine Agent Setup Guide (Rule-Based)")
    print("="*70 + "\n")
    
    env_file = Path.cwd() / ".env"
    print(f"📝 설정 파일: {env_file}\n")
    
    print("【 Step 1: LLM Provider 선택 】")
    print("-" * 70)
    print("""
🔹 Google Gemini (추천)
   - LLM_PROVIDER=google
   - LLM_MODEL=gemini-2.0-flash
   - GEMINI_API_KEY=<your_api_key>
   - 획득: https://aistudio.google.com/apikey

🔹 Anthropic Claude
   - LLM_PROVIDER=anthropic
   - LLM_MODEL=claude-3-5-sonnet-20240620
   - ANTHROPIC_API_KEY=<your_api_key>
   - 획득: https://console.anthropic.com/
    """)
    
    print("【 Step 2: Redmine 설정 】")
    print("-" * 70)
    print("""
   - REDMINE_URL=http://localhost:3000
   - REDMINE_API_KEY=<your_redmine_api_key>
    """)
    
    print("【 Step 3: .env 파일 생성 】\n")
    template = """# LLM Configuration
LLM_PROVIDER=google
LLM_MODEL=gemini-1.5-flash
GEMINI_API_KEY=your_gemini_api_key_here

# Redmine Configuration
REDMINE_URL=http://localhost:3000
REDMINE_API_KEY=your_redmine_api_key_here

# Optional
SERVER_PORT=8000
REPORT_PROJECT_IDS=2
    """
    print(template)

def interactive_setup_with_agent():
    """Agent 기반 대화형 설정"""
    import asyncio
    from src.agent import create_agent
    from langchain_core.messages import HumanMessage

    print("\n" + "="*70)
    print("🤖 Agent-Assisted Setup")
    print("="*70 + "\n")

    missing_vars = check_missing_vars()
    print("📋 누락된 환경변수:\n")
    for var, desc in missing_vars.items():
        print(f"  • {var:<30} - {desc}")
    print()

    setup_prompt = f"""
다음 환경변수들을 설정해야 합니다:
{chr(10).join([f'{var}: {desc}' for var, desc in missing_vars.items()])}

각각이 무엇인지, 어디서 어떻게 얻는지 상세히 설명해주고,
.env 파일에 추가할 정확한 형식을 보여줘.
    """

    try:
        state = {
            "messages": [HumanMessage(content=setup_prompt)],
            "user_id": "setup",
            "intent": "",
            "tool_calls": [],
            "tool_results": [],
            "rag_context": "",
            "active_skills": [],
            "mcp_tools": [],
            "tool_registry": {},
            "tool_definitions": {},
            "tool_mapping": {},
            "selected_tool_names": [],
            "forbidden_tools": [],
            "error": None,
            "final_answer": None,
        }

        result = asyncio.run(create_agent().ainvoke(state))
        print("\n" + "="*70)
        print("Agent 가이드:")
        print("="*70)
        print(result.get('final_answer', ''))

    except Exception as e:
        print(f"⚠️ Agent 실행 오류: {e}")
        print_rule_based_guide()

def setup_mode(interactive=False):
    """Setup 모드 실행"""
    print("\n" + "🔧 "*10)
    print("Redmine Agent Setup Mode")
    print("🔧 "*10 + "\n")

    
    missing_vars = check_missing_vars()
    
    if not missing_vars:
        print("✅ 모든 환경변수가 설정되었습니다!")
        print("   CLI 모드: python app.py --mode cli")
        print("   서버 모드: python app.py --mode server\n")
        return
    
    # LLM 설정이 있으면 Agent 기반, 없으면 Rule-based
    if has_llm_config() and interactive:
        interactive_setup_with_agent()
    else:
        print_rule_based_guide()
    
    print("\n" + "="*70)
    print("💡 다음 단계:")
    print("="*70)
    print("""
1. 위 가이드에 따라 .env 파일을 생성하세요.
2. API 키들을 각 공급자에서 발급받아 입력하세요.
3. 저장 후 다시 실행하세요:
   - python app.py --mode cli
   - python app.py --mode server
   - python app.py --mode setup (설정 재확인)
    """)

def validate_setup():
    """현재 설정의 유효성 검증 및 상태 표시"""
    print("\n" + "="*70)
    print("📊 현재 설정 상태")
    print("="*70 + "\n")
    
    missing_vars = check_missing_vars()
    
    if missing_vars:
        print(f"❌ {len(missing_vars)}개의 누락된 환경변수:\n")
        for var, desc in missing_vars.items():
            print(f"  • {var:<30} ❌ {desc}")
        print()
        return False
    else:
        print("✅ 모든 필수 환경변수가 설정됨:\n")
        print(f"  • LLM_PROVIDER: {os.getenv('LLM_PROVIDER')}")
        print(f"  • LLM_MODEL: {os.getenv('LLM_MODEL')}")
        provider = os.getenv('LLM_PROVIDER', '').lower()
        if provider in PROVIDER_VARS:
            api_key_var = list(PROVIDER_VARS[provider].keys())[0]
            print(f"  • {api_key_var}: {'✅ 설정됨' if os.getenv(api_key_var) else '❌ 미설정'}")
        print(f"  • REDMINE_URL: {os.getenv('REDMINE_URL')}")
        print(f"  • REDMINE_API_KEY: {'✅ 설정됨' if os.getenv('REDMINE_API_KEY') else '❌ 미설정'}")
        print()
        return True