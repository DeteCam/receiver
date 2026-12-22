"""조립하기 전후에 머리 제어판(Pico)을 사람이 직접 확인하는 메뉴.

    pip install pyserial
    python3 host/bench_test.py            포트를 스스로 찾는다
    python3 host/bench_test.py COM3       포트를 정해 준다

모터를 돌리는 항목은 돌리기 전에 한 번 더 묻는다. 끝내거나 창을 닫으면 모터와 안테나 스위치가 모두 꺼진다.
"""
import sys
import time

from head_link import STATES, HeadError, HeadLink

CTRL1_GPIO = 2
FAULTS = {
    "limit": "각도가 45도를 넘어 모터를 끊었습니다.",
    "track": "돌린 만큼 각도가 변하지 않아 모터를 끊었습니다. 걸렸거나, 반대로 돌거나, 감속비가 다릅니다.",
    "sensor": "기울기 센서가 답하지 않아 모터를 끊었습니다. 센서 선 4개를 확인하세요.",
}


def ask(question):
    try:
        return input(question).strip()
    except EOFError:
        return ""


def may_turn(what):
    print(f"\n{what}")
    print("머리 둘레에 손과 선이 없는지 보세요. 멈추려면 Ctrl+C를 누르거나 전원 스위치를 내리세요.")
    return ask("돌릴까요? (y를 누르면 돌립니다) ").lower() == "y"


def number(question, lowest, highest):
    text = ask(question)
    try:
        value = float(text)
    except ValueError:
        value = None
    if value is None or not lowest <= value <= highest:
        print(f"{lowest}부터 {highest} 사이의 숫자를 넣어 주세요.")
        return None
    return value


def levels_text(levels):
    marks = ["H" if levels >> (CTRL1_GPIO + i) & 1 else "L" for i in range(9)]
    return "  ".join(" ".join(marks[i:i + 3]) for i in (0, 3, 6))


# ---------------------------------------------------------------- 항목

def show_status(head):
    info, status = head.info, head.status()
    print(f"펌웨어 {info['fw']}, 기판 번호 {info['board']}")
    if info["restart"] == "watchdog":
        print("주의: 프로그램이 멈춰서 스스로 다시 켜진 적이 있습니다.")
    sensor = status["sensor"]
    print(f"기울기 센서: {f'찾음(주소 {sensor:#04x})' if sensor else '못 찾음. 선과 3.3 V를 확인하세요.'}")
    if "deg" in status:
        print(f"지금 각도: {status['deg']:+.2f}도 (+는 머리 위쪽이 방 쪽으로 숙인 것)")
    print(f"안테나: {status['sw'] or '모두 끔'}, 모터 드라이버: {'켜짐' if status['motor'] != 'off' else '꺼짐'}")
    print(f"Pico 온도: 약 {status['temp']:.0f}도 (정확하지 않은 값)")
    if status["fault"] != "none":
        print(FAULTS[status["fault"]])


def check_lines(head):
    """제어선이 서로 붙거나 3.3 V · GND에 닿았는지 본다. 선이 빠진 것은 찾지 못한다."""
    bad = {}
    one_high = [1 << (CTRL1_GPIO + i) for i in range(9)]      # two joined lines cannot both be right
    for wanted in [*one_high, 0x7FC]:
        read = head.switch_levels(wanted).levels
        for i in range(9):
            if (read ^ wanted) >> (CTRL1_GPIO + i) & 1:
                bad.setdefault(i + 1, wanted >> (CTRL1_GPIO + i) & 1)
    head.switch(0)
    for line, wanted in bad.items():
        stuck = "GND나 옆 선" if wanted else "3.3 V나 옆 선"
        print(f"CTRL{line}(GP{line + 1}): {'H' if wanted else 'L'}로 했는데 반대로 읽힙니다. {stuck}에 닿았는지 보세요.")
    if not bad:
        print("제어선 9개가 모두 시킨 대로 읽힙니다. 서로 붙은 선은 없습니다.")
    print("선이 빠졌는지는 이 시험으로 알 수 없습니다. 3번 항목으로 스위치 쪽 핀의 전압을 재세요.")


def step_switch(head):
    print("상태를 하나씩 켭니다. 멀티미터로 스위치 쪽 핀을 재어 배선표와 견주세요. H는 3.3 V, L은 0 V입니다.")
    print(f"{'':10}CTRL1~3  4~6  7~9")
    for state in range(STATES):
        change = head.switch(state)
        print(f"{f'CH{state}' if state else '모두 끔':8}{levels_text(change.levels)}   {change.levels:#05x}")
        if ask("  Enter = 다음, q = 그만 ").lower() == "q":
            break
    head.switch(0)
    print("모두 끔으로 돌려 놓았습니다.")


def watch_angle(head):
    print("10초 동안 각도를 보여 줍니다. 머리를 손으로 조금 기울여 부호를 확인하세요.")
    print("머리 위쪽이 방 쪽으로 숙으면 +, 벽 쪽으로 젖히면 -가 맞습니다.")
    head.angle()
    for _ in range(20):
        time.sleep(0.5)
        angle = head.angle()
        print(f"  {angle.mean:+7.2f}도  흔들림 {angle.highest - angle.lowest:.2f}도" if angle else "  값이 없습니다.")


def check_direction(head):
    if not may_turn("모터를 5도만 돌려 방향과 감속비를 잽니다."):
        return
    turned = head.jog(5)
    moved = turned["deg"] - turned["from"]
    if abs(moved) < 0.5:
        print(f"머리가 거의 움직이지 않았습니다({moved:+.2f}도). 모터 선, 15 V, Vref를 확인하세요.")
        return
    if moved < 0:
        direction = -int(head.settings()["dir"])
        head.set("dir", direction)
        print(f"반대로 돌았습니다({moved:+.2f}도). 방향 설정(dir)을 {direction}로 바꿨습니다.")
    if not may_turn("이제 -10도에서 +10도까지 돌려 감속비를 잽니다."):
        return
    head.nod(-10)
    turned = head.jog(20)
    moved = turned["deg"] - turned["from"]
    gear = abs(turned["steps"]) * 360 / 1600 / moved
    print(f"{turned['steps']}스텝에 {moved:.2f}도 돌았습니다. 감속비는 {gear:.2f}입니다.")
    if not 45 < gear < 57:
        print("산 감속기는 약 51입니다. 차이가 크니 축이 미끄러지는지, 각도 보정이 맞는지 먼저 보세요.")
    elif ask("이 감속비를 쓸까요? (y) ").lower() == "y":
        head.set("gear", round(gear, 2))
        print("바꿨습니다. 7번으로 저장해야 껐다 켜도 남습니다.")


def nod_three(head):
    if not may_turn("머리를 -40도, 0도, +40도, 0도 순서로 끄덕입니다."):
        return
    for target in (-40, 0, 40, 0):
        started = time.monotonic()
        reached = head.nod(target)
        seconds = time.monotonic() - started
        time.sleep(1)
        head.angle()
        time.sleep(1)
        still = head.angle()
        text = f"{target:+4d}도: 멈춘 각도 {reached:+.2f}도, {seconds:.1f}초 걸림"
        if still:
            text += f", 멈춘 뒤 흔들림 {still.highest - still.lowest:.2f}도, 1초 뒤 {still.mean:+.2f}도"
        print(text)
    print("드라이버를 끈 뒤에도 각도가 그대로면 머리가 스스로 버티는 것입니다.")


def set_values(head):
    print("지금 값:")
    for name, value in head.settings().items():
        if name != "saved":
            print(f"  {name:7}{value}")
    print("뜻과 범위는 firmware/README.md의 설정 표에 있습니다.")
    name = ask("바꿀 이름 (그냥 Enter = 바꾸지 않음) ")
    if name:
        value = number("새 값 ", -10000, 10000)
        if value is None:
            return
        head.set(name, value)
    if ask("지금 값을 Pico에 저장할까요? (y) ").lower() == "y":
        head.save()
        print("저장했습니다.")


def set_level(head):
    print("받침을 평평한 곳에 두고 머리 상자 윗면이 수평인 채로 두세요(보정 절차 8절).")
    if ask("준비됐으면 y ").lower() != "y":
        return
    head.angle()
    time.sleep(3)
    angle = head.angle()
    if angle is None:
        print("각도를 읽지 못했습니다.")
        return
    zero = head.settings()["zero"] + angle.mean
    head.set("zero", round(zero, 3))
    print(f"0도를 {angle.mean:+.2f}도만큼 옮겼습니다(zero = {zero:.3f}). 7번으로 저장하세요.")


def hold_for_string(head):
    if not may_turn("줄을 묶을 수 있게 머리를 -40도로 보내고 모터를 켜 둡니다."):
        return
    head.command("hold 1")
    try:
        print(f"{head.nod(-40):+.2f}도에서 모터가 머리를 붙잡고 있습니다. 조립 순서 G1대로 줄을 묶으세요.")
        ask("다 묶었으면 Enter (모터를 끕니다) ")
    finally:
        head.command("hold 0")
    print("모터를 껐습니다. 6번으로 끝까지 움직여 줄이 느슨하지 않은지 보세요.")


MENU = [
    ("연결과 센서 확인", show_status),
    ("제어선 9개가 서로 붙었는지 보기", check_lines),
    ("안테나 스위치를 하나씩 켜기(멀티미터로 재기)", step_switch),
    ("각도 보기", watch_angle),
    ("모터 방향과 감속비 재기", check_direction),
    ("세 자세로 끄덕이기", nod_three),
    ("설정 보기, 바꾸기, 저장", set_values),
    ("수평일 때를 0도로 맞추기", set_level),
    ("줄을 묶는 동안 -40도에서 붙잡아 두기", hold_for_string),
]


def run(head, action):
    try:
        action(head)
    except KeyboardInterrupt:
        head.stop()
        print("\n멈췄습니다.")
    except HeadError as error:
        print(f"안 됐습니다: {error}")
        fault = head.status()["fault"]
        if fault != "none":
            print(FAULTS[fault])
            if ask("고쳤으면 y를 눌러 고장 표시를 지우세요. ").lower() == "y":
                head.clear_fault()


def menu(head):
    run(head, show_status)
    while True:
        print()
        for i, (title, _) in enumerate(MENU, 1):
            print(f"  {i}. {title}")
        choice = ask("번호 (q = 끝) ").lower()
        if choice in ("q", ""):
            return
        if choice.isdigit() and 1 <= int(choice) <= len(MENU):
            print()
            run(head, MENU[int(choice) - 1][1])


def main():
    try:
        head = HeadLink(sys.argv[1] if len(sys.argv) > 1 else None)
    except ModuleNotFoundError:
        sys.exit("pyserial이 없습니다. pip install pyserial 을 먼저 하세요.")
    except (HeadError, OSError) as error:
        sys.exit(f"머리 제어판에 연결하지 못했습니다: {error}")
    try:
        with head:
            menu(head)
    except KeyboardInterrupt:
        print()
    except HeadError as error:
        sys.exit(f"머리 제어판과 연결이 끊겼습니다: {error}")
    print("모터와 안테나 스위치를 모두 끄고 끝냈습니다.")


if __name__ == "__main__":
    main()
