"""async/await. Run: python code/ch01/async_demo.py"""
import asyncio
import time


async def call_model(name: str, seconds: float) -> str:
    await asyncio.sleep(seconds)          # stands for network I/O; the loop runs others meanwhile
    return f"{name} done"


async def one_by_one():
    return [await call_model("a", 0.3), await call_model("b", 0.3)]


async def together():
    return await asyncio.gather(call_model("a", 0.3), call_model("b", 0.3))


async def limited(n: int, limit: int):
    """Customer APIs have rate limits. A semaphore caps calls in flight."""
    gate = asyncio.Semaphore(limit)

    async def one(i: int):
        async with gate:
            return await call_model(f"job{i}", 0.1)

    async with asyncio.TaskGroup() as group:        # if one fails, the rest are cancelled
        tasks = [group.create_task(one(i)) for i in range(n)]
    return [t.result() for t in tasks]


async def with_timeout():
    try:
        async with asyncio.timeout(0.1):
            await call_model("slow", 5)
    except TimeoutError:
        return "timed out, use fallback"


async def blocking_mistake():
    async def bad():
        time.sleep(0.3)                    # blocks the whole event loop

    async def good():
        await asyncio.to_thread(time.sleep, 0.3)   # move blocking work to a thread

    results = {}
    for label, fn in (("blocking", bad), ("to_thread", good)):
        start = time.perf_counter()
        await asyncio.gather(fn(), fn())
        results[label] = round(time.perf_counter() - start, 1)
    return results


async def main():
    for label, coro in (("sequential", one_by_one()), ("concurrent", together())):
        start = time.perf_counter()
        await coro
        print(f"{label}: {time.perf_counter() - start:.1f}s")
    start = time.perf_counter()
    done = await limited(6, 2)
    print(f"6 jobs, 2 at a time: {time.perf_counter() - start:.1f}s, {len(done)} results")
    print(await with_timeout())
    print(await blocking_mistake())


asyncio.run(main())
