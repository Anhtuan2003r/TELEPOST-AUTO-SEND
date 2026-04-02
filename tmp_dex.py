import asyncio
import aiohttp
import json

async def main():
    async with aiohttp.ClientSession(headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}) as session:
        # Get latest profiles
        url = "https://api.dexscreener.com/token-profiles/latest/v1"
        async with session.get(url) as resp:
            data = await resp.json()
            if data:
                print("LATEST PROFILES:")
                print(json.dumps(data[0], indent=2))
                
                token_address = data[0].get("tokenAddress")
                if token_address:
                    url2 = f"https://api.dexscreener.com/latest/dex/tokens/{token_address}"
                    async with session.get(url2) as resp2:
                        data2 = await resp2.json()
                        print("\nTOKEN PAIRS (WITH CREATION TIME):")
                        if data2.get("pairs") and len(data2["pairs"]) > 0:
                            print(json.dumps(data2["pairs"][0], indent=2))
                        else:
                            print("No pairs found or unexpected format:")
                            print(json.dumps(data2, indent=2))

asyncio.run(main())
