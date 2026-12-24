import asyncio

async def query(name, delay):
    print("发出", name)
    try:
        await asyncio.sleep(delay)
        return name + "查到了"
    finally:
        print("结束", name)

async def main():
    first = query("身份", 0.01)
    second = asyncio.wait_for(query("权限", 0.15), timeout=0.05)
    results = await asyncio.gather(first, second, return_exceptions=True)
    for item in results:
        print("权限未核实" if isinstance(item, asyncio.TimeoutError) else item)

if __name__ == "__main__":
    asyncio.run(main())
