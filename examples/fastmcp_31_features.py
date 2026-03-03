"""
FastMCP 3.1 핵심 기능 예제

이 파일은 FastMCP 3.1의 주요 기능들을 직접 실행하며 확인할 수 있는 예제입니다.
실행 방법: uv run python examples/fastmcp_31_features.py

다루는 기능:
  1. Tools  — 기본 도구, Context, 태그
  2. Resources — 정적 리소스 및 리소스 템플릿
  3. Prompts  — 프롬프트 템플릿
  4. Server Composition — 서브서버 마운트 + 네임스페이스
  5. Transforms — ResourcesAsTools, PromptsAsTools
  6. BM25 Search Transform — 자연어로 도구 탐색
  7. Client SDK — in-memory 전송으로 서버 기능 호출
"""

import asyncio
from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastmcp import Client, Context, FastMCP
from fastmcp.client.transports import FastMCPTransport
from fastmcp.server.transforms import PromptsAsTools, ResourcesAsTools
from fastmcp.server.transforms.search.bm25 import BM25SearchTransform


# ─────────────────────────────────────────────────────────────
# 1. Lifespan — 서버 시작/종료 훅
# ─────────────────────────────────────────────────────────────


@asynccontextmanager
async def app_lifespan(server: FastMCP):
    """서버 시작/종료 시 실행되는 lifespan 핸들러.

    yield 앞은 startup, yield 뒤는 shutdown 로직입니다.
    yield 값은 Context.state 를 통해 도구 내에서 접근할 수 있습니다.
    """
    print("[Lifespan] 서버 시작 — DB 연결, 캐시 초기화 등")
    yield {"db": "connected", "cache": {}}
    print("[Lifespan] 서버 종료 — 정리 작업")


# ─────────────────────────────────────────────────────────────
# 2. 메인 서버 구성
# ─────────────────────────────────────────────────────────────

mcp = FastMCP(
    name="FastMCP-3.1-Demo",
    instructions="FastMCP 3.1 기능 데모 서버입니다.",
    lifespan=app_lifespan,
)


# ─────────────────────────────────────────────────────────────
# 3. Tools
# ─────────────────────────────────────────────────────────────


@mcp.tool
def add(x: int, y: int) -> int:
    """두 정수를 더합니다."""
    return x + y


@mcp.tool
def multiply(x: float, y: float) -> float:
    """두 수를 곱합니다."""
    return x * y


@mcp.tool
async def greet(
    name: Annotated[str, "인사할 대상 이름"],
    ctx: Context,
) -> str:
    """이름을 받아 인사 메시지를 반환합니다. Context 사용 예시."""
    await ctx.info(f"greet 도구 실행: name={name}")
    return f"안녕하세요, {name}님! FastMCP 3.1에 오신 것을 환영합니다."


@mcp.tool(tags={"math"})
def power(base: float, exponent: float) -> float:
    """거듭제곱을 계산합니다."""
    return base**exponent


@mcp.tool(tags={"search", "utility"})
def search_items(
    query: Annotated[str, "검색어"],
    limit: Annotated[int, "최대 결과 수"] = 5,
) -> str:
    """아이템을 검색합니다 (데모용 더미 데이터). JSON 문자열로 반환합니다."""
    import json

    items = [
        {"id": 1, "name": "Python 책", "category": "programming"},
        {"id": 2, "name": "FastAPI 가이드", "category": "web"},
        {"id": 3, "name": "MCP 프로토콜 문서", "category": "protocol"},
        {"id": 4, "name": "Pydantic 튜토리얼", "category": "validation"},
        {"id": 5, "name": "Async Python", "category": "programming"},
    ]
    filtered = [i for i in items if query.lower() in i["name"].lower()]
    return json.dumps(filtered[:limit], ensure_ascii=False)


# ─────────────────────────────────────────────────────────────
# 4. Resources — 정적 리소스 & 리소스 템플릿
# ─────────────────────────────────────────────────────────────


@mcp.resource("data://config")
def get_config() -> str:
    """서버 설정 정보를 반환합니다."""
    import json

    return json.dumps(
        {
            "version": "3.1",
            "features": ["tools", "resources", "prompts", "transforms", "middleware"],
            "transports": ["stdio", "sse", "streamable-http"],
        },
        ensure_ascii=False,
        indent=2,
    )


@mcp.resource("data://users/{user_id}", name="user_profile")
def get_user(user_id: str) -> str:
    """사용자 ID로 프로필을 조회합니다 (리소스 템플릿 예시)."""
    import json

    users = {
        "alice": {"name": "Alice Kim", "role": "admin", "language": "ko"},
        "bob": {"name": "Bob Lee", "role": "developer", "language": "en"},
    }
    user = users.get(user_id, {"name": "Unknown", "role": "guest"})
    return json.dumps({"user_id": user_id, **user}, ensure_ascii=False, indent=2)


# ─────────────────────────────────────────────────────────────
# 5. Prompts
# ─────────────────────────────────────────────────────────────


@mcp.prompt
def code_review_prompt(
    language: Annotated[str, "프로그래밍 언어 (예: Python, TypeScript)"],
    code: Annotated[str, "리뷰할 코드"],
) -> str:
    """코드 리뷰를 위한 프롬프트 템플릿."""
    return (
        f"다음 {language} 코드를 리뷰해 주세요:\n\n"
        f"```{language.lower()}\n{code}\n```\n\n"
        "다음 항목을 중심으로 피드백해 주세요:\n"
        "1. 버그 및 잠재적 오류\n"
        "2. 코드 가독성\n"
        "3. 성능 최적화\n"
        "4. 보안 취약점"
    )


@mcp.prompt
def translate_prompt(
    text: Annotated[str, "번역할 텍스트"],
    target_language: Annotated[str, "목표 언어"] = "English",
) -> str:
    """번역 프롬프트 템플릿."""
    return f"다음 텍스트를 {target_language}로 번역해 주세요:\n\n{text}"


# ─────────────────────────────────────────────────────────────
# 6. 서브서버 마운트 + 네임스페이스 (Server Composition)
# ─────────────────────────────────────────────────────────────

math_server = FastMCP("MathServer")


@math_server.tool
def fibonacci(n: int) -> list[int]:
    """n개의 피보나치 수열 항을 반환합니다."""
    if n <= 0:
        return []
    result = [0, 1]
    for _ in range(n - 2):
        result.append(result[-1] + result[-2])
    return result[:n]


@math_server.tool
def factorial(n: int) -> int:
    """n의 팩토리얼을 계산합니다."""
    if n < 0:
        raise ValueError("음수의 팩토리얼은 정의되지 않습니다.")
    value = 1
    for i in range(2, n + 1):
        value *= i
    return value


# math_server를 "math" 네임스페이스로 마운트
# → fibonacci → math_fibonacci, factorial → math_factorial
mcp.mount(math_server, namespace="math")


# ─────────────────────────────────────────────────────────────
# 7. Transforms — ResourcesAsTools & PromptsAsTools
# ─────────────────────────────────────────────────────────────

# 도구만 지원하는 클라이언트를 위해 리소스/프롬프트를 도구로도 노출
mcp.add_transform(ResourcesAsTools(mcp))
mcp.add_transform(PromptsAsTools(mcp))


# ─────────────────────────────────────────────────────────────
# 8. BM25 Search Transform — 별도 서버에서 시연
#    (BM25는 list_tools 를 search_tools / call_tool 로 교체하므로
#     기본 도구 호출 데모와 분리)
# ─────────────────────────────────────────────────────────────

search_demo = FastMCP("SearchDemo")


@search_demo.tool
def compute_average(numbers: list[float]) -> float:
    """Calculate the average of a list of numbers."""
    return sum(numbers) / len(numbers) if numbers else 0.0


@search_demo.tool
def count_words(text: str) -> int:
    """Count the number of words in a text string."""
    return len(text.split())


@search_demo.tool
def reverse_string(text: str) -> str:
    """Reverse a string character by character."""
    return text[::-1]


@search_demo.tool
def celsius_to_fahrenheit(celsius: float) -> float:
    """Convert a temperature from Celsius to Fahrenheit."""
    return celsius * 9 / 5 + 32


# BM25SearchTransform: list_tools를 search_tools + call_tool 로 교체
# 원래 도구들은 search_tools 쿼리 또는 call_tool 프록시로만 접근 가능
search_demo.add_transform(
    BM25SearchTransform(
        max_results=3,
        search_tool_name="search_tools",
        call_tool_name="call_tool",
    )
)


# ─────────────────────────────────────────────────────────────
# 9. Demo 함수들
# ─────────────────────────────────────────────────────────────


async def demo_tools(client: Client) -> None:
    print("\n" + "─" * 50)
    print("【Tools 데모】")
    print("─" * 50)

    tools = await client.list_tools()
    print(f"등록된 도구 수: {len(tools)}")
    for t in tools:
        print(f"  ✔ {t.name}")

    # 기본 수치 도구
    r = await client.call_tool("add", {"x": 10, "y": 32})
    print(f"\nadd(10, 32)          = {r.data}")

    r = await client.call_tool("multiply", {"x": 3.14, "y": 2.0})
    print(f"multiply(3.14, 2.0)  = {r.data}")

    r = await client.call_tool("power", {"base": 2, "exponent": 10})
    print(f"power(2, 10)         = {r.data}")

    # Context를 사용하는 비동기 도구
    r = await client.call_tool("greet", {"name": "개발자"})
    print(f"greet('개발자')       = {r.data}")

    # 태그가 있는 도구
    r = await client.call_tool("search_items", {"query": "Python", "limit": 3})
    print(f"search_items('Python') = {r.data}")

    # 네임스페이스가 적용된 수학 도구 (math_server 에서 마운트됨)
    r = await client.call_tool("math_fibonacci", {"n": 8})
    print(f"math_fibonacci(8)    = {r.data}")

    r = await client.call_tool("math_factorial", {"n": 6})
    print(f"math_factorial(6)    = {r.data}")


async def demo_resources(client: Client) -> None:
    print("\n" + "─" * 50)
    print("【Resources 데모】")
    print("─" * 50)

    resources = await client.list_resources()
    print(f"등록된 정적 리소스 수: {len(resources)}")
    for r in resources:
        print(f"  ✔ {r.uri}  ({r.name})")

    templates = await client.list_resource_templates()
    print(f"등록된 리소스 템플릿 수: {len(templates)}")
    for t in templates:
        print(f"  ✔ {t.uriTemplate}  ({t.name})")

    # 정적 리소스 읽기
    result = await client.read_resource("data://config")
    print(f"\ndata://config:\n{result[0].text}")

    # 템플릿 리소스 읽기 (URI 파라미터 채워서 호출)
    result = await client.read_resource("data://users/alice")
    print(f"\ndata://users/alice:\n{result[0].text}")


async def demo_prompts(client: Client) -> None:
    print("\n" + "─" * 50)
    print("【Prompts 데모】")
    print("─" * 50)

    prompts = await client.list_prompts()
    print(f"등록된 프롬프트 수: {len(prompts)}")
    for p in prompts:
        print(f"  ✔ {p.name}: {p.description}")

    # 코드 리뷰 프롬프트 렌더링
    result = await client.get_prompt(
        "code_review_prompt",
        {"language": "Python", "code": "def hello():\n    print('world')"},
    )
    rendered = result.messages[0].content.text
    print(f"\ncode_review_prompt 렌더링 (앞 250자):\n{rendered[:250]}...")

    # 번역 프롬프트 렌더링
    result = await client.get_prompt(
        "translate_prompt",
        {"text": "안녕하세요, FastMCP!", "target_language": "Japanese"},
    )
    print(f"\ntranslate_prompt 렌더링:\n{result.messages[0].content.text}")


async def demo_transforms(client: Client) -> None:
    print("\n" + "─" * 50)
    print("【Transforms 데모 (ResourcesAsTools / PromptsAsTools)】")
    print("─" * 50)

    # ResourcesAsTools: 'list_resources' 도구가 생성됨
    r = await client.call_tool("list_resources", {})
    print("list_resources 도구 결과 (앞 300자):")
    print(str(r.data)[:300] + "...\n")

    # ResourcesAsTools: 'read_resource' 도구가 생성됨
    r = await client.call_tool("read_resource", {"uri": "data://config"})
    print("read_resource('data://config') 도구 결과:")
    print(str(r.data)[:200] + "...\n")

    # PromptsAsTools: 'list_prompts' 도구가 생성됨
    r = await client.call_tool("list_prompts", {})
    print("list_prompts 도구 결과 (앞 200자):")
    print(str(r.data)[:200] + "...")


async def demo_bm25_search(client: Client) -> None:
    print("\n" + "─" * 50)
    print("【BM25 Search Transform 데모】")
    print("─" * 50)

    # BM25 활성화 시 list_tools는 search_tools + call_tool 만 반환
    tools = await client.list_tools()
    print(f"list_tools 결과: {[t.name for t in tools]}")
    print("→ 원래 도구들은 숨겨지고 search/call 도구만 노출됩니다.\n")

    # search_tools: 자연어 쿼리로 도구 탐색 (BM25는 영문 토크나이저 사용)
    # r.content[0].text 로 JSON 원문을 가져옵니다
    r = await client.call_tool("search_tools", {"query": "calculate average numbers"})
    print("search_tools('calculate average numbers'):")
    print(r.content[0].text)

    r = await client.call_tool("search_tools", {"query": "count words text"})
    print("\nsearch_tools('count words text'):")
    print(r.content[0].text)

    # call_tool: 이름으로 숨겨진 도구 직접 실행
    r = await client.call_tool(
        "call_tool",
        {"name": "celsius_to_fahrenheit", "arguments": {"celsius": 100}},
    )
    print(f"\ncall_tool('celsius_to_fahrenheit', 100°C) = {r.data}")


async def main() -> None:
    print("FastMCP 3.1 기능 데모 시작")
    print("=" * 50)

    # ── 메인 서버 데모 ──────────────────────────────────
    async with Client(transport=FastMCPTransport(mcp)) as client:
        await demo_tools(client)
        await demo_resources(client)
        await demo_prompts(client)
        await demo_transforms(client)

    # ── BM25 Search 서버 데모 ────────────────────────────
    async with Client(transport=FastMCPTransport(search_demo)) as client:
        await demo_bm25_search(client)

    print("\n" + "=" * 50)
    print("데모 완료!")


if __name__ == "__main__":
    asyncio.run(main())
