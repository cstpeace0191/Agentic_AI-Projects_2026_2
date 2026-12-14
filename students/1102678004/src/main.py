import argparse
import asyncio

from google.adk.models.base_llm import BaseLlm
from google.adk.runners import InMemoryRunner
from google.genai import types

from agent import BOOKING_REQUEST, DemoModel, create_booking_agent

APP_NAME = "room_booking_undo"
USER_ID = "demo_user"


def cancel_booking(bookings: dict[str, dict[str, str]], booking_id: str) -> None:
    """Release the hold created by this booking request."""
    bookings.pop(booking_id, None)


async def run_scenario(
    title: str, *, model: BaseLlm | str, confirm_ok: bool, compensate: bool
) -> None:
    bookings: dict[str, dict[str, str]] = {}
    agent = create_booking_agent(bookings, model)

    # Adapted from the ADK rewind_session example: run an invocation and
    # use its ID to restore the session to before that request.
    async with InMemoryRunner(agent=agent, app_name=APP_NAME) as runner:
        session = await runner.session_service.create_session(
            app_name=APP_NAME, user_id=USER_ID
        )
        print(f"\n[{title}]")
        print(f"  요청  {BOOKING_REQUEST}")
        message = types.Content(
            role="user", parts=[types.Part.from_text(text=BOOKING_REQUEST)]
        )

        booking_id = None
        async for event in runner.run_async(
            user_id=USER_ID, session_id=session.id, new_message=message
        ):
            if event.content is None:
                continue
            for part in event.content.parts or []:
                response = part.function_response
                if response and response.name == "reserve_room":
                    booking_id = event.invocation_id

        if booking_id is None or booking_id not in bookings:
            raise RuntimeError("ADK 도구가 가예약을 만들지 못했습니다.")

        booking = bookings[booking_id]
        print(f"  가예약  {booking['room']} · {booking['time']}")

        if confirm_ok:
            booking["status"] = "confirmed"
            print("  확정 결과  성공")
        else:
            print("  확정 결과  실패")
            if compensate:
                cancel_booking(bookings, booking_id)
                print("  보상 트랜잭션  해당 가예약 취소")

            await runner.rewind_async(
                user_id=USER_ID,
                session_id=session.id,
                rewind_before_invocation_id=booking_id,
            )
            print("  ADK 세션 되감기 완료")

        final_session = await runner.session_service.get_session(
            app_name=APP_NAME, user_id=USER_ID, session_id=session.id
        )
        if final_session is None:
            raise RuntimeError("시연 결과를 확인할 ADK 세션을 찾지 못했습니다.")

        session_status = "있음" if final_session.state.get("booking_id") else "없음"
        print(f"  최종 상태  세션 예약 ID {session_status} · 활성 예약 {len(bookings)}건")


async def main(model_name: str | None) -> None:
    model = model_name or DemoModel()
    mode = model_name or "API 키 없는 데모 모델"
    print(f"회의실 예약 되감기 · {mode}")

    await run_scenario("기본 되감기", model=model, confirm_ok=False, compensate=False)
    await run_scenario("보상 후 되감기", model=model, confirm_ok=False, compensate=True)
    await run_scenario("정상 확정", model=model, confirm_ok=True, compensate=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Google ADK 회의실 예약 되감기 데모")
    parser.add_argument("--model", help="사용할 Gemini 모델 이름. 기본값은 로컬 데모 모델.")
    asyncio.run(main(parser.parse_args().model))
