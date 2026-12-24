import asyncio
from unittest.mock import AsyncMock

async def run():
    slots = asyncio.Semaphore(2)
    slow_started = asyncio.Event()
    never = asyncio.Event()
    active = peak = 0
    async def query(name):
        nonlocal active, peak
        async with slots:
            active += 1
            peak = max(peak, active)
            try:
                if name == "权限":
                    slow_started.set()
                    await never.wait()
                return name + "查到了"
            finally:
                active -= 1

    service = AsyncMock(side_effect=query)
    slow = asyncio.create_task(service("权限"))
    await slow_started.wait()
    print(await service("身份"))
    try:
        await asyncio.wait_for(slow, timeout=0.01)
    except asyncio.TimeoutError:
        print("权限未核实")
    assert slow.cancelled() and active == 0
    await asyncio.wait_for(slots.acquire(), timeout=1)
    await asyncio.wait_for(slots.acquire(), timeout=1)
    slots.release()
    slots.release()
    print("峰值并发", peak, "已回收 2 个连接名额")
    assert peak == 2 and service.await_count == 2

def test_timeout():
    asyncio.run(run())

if __name__ == "__main__":
    test_timeout()
