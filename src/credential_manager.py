import os


class CredentialManager:
    """서비스별 인증 정보를 실행 컨텍스트에서 관리.

    AgentState 직렬화 대상이 아니므로 DB 체크포인트에 노출되지 않는다.
    MCP 서버 config의 env 값에서 ${VAR} 패턴을 프로세스 환경변수로 치환한다.
    """

    def resolve_env(self, raw_env: dict) -> dict:
        """${VAR} 패턴을 현재 프로세스 환경변수로 치환한다."""
        return {k: os.path.expandvars(str(v)) for k, v in raw_env.items()}

    def build_server_env(self, server_config: dict) -> dict:
        """서버 실행에 필요한 최종 환경변수 dict를 구성한다."""
        resolved = self.resolve_env(server_config.get("env", {}))
        return {**os.environ, **resolved}


credential_manager = CredentialManager()
