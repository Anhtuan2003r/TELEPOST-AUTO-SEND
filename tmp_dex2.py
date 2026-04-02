import asyncio
import aiohttp
import json
import time

async def main():
    async with aiohttp.ClientSession(headers={"User-Agent": "Mozilla/5.0"}) as session:
        url = "https://api.dexscreener.com/token-profiles/latest/v1"
        try:
            async with session.get(url, timeout=10) as resp:
                data = await resp.json()
                addresses = [profile.get("tokenAddress") for profile in data[:30] if profile.get("tokenAddress")]
                print(f"Got {len(addresses)} addresses.")
                
                if addresses:
                    url2 = f"https://api.dexscreener.com/latest/dex/tokens/{','.join(addresses)}"
                    async with session.get(url2, timeout=10) as resp2:
                        pairs_data = await resp2.json()
                        pairs = pairs_data.get("pairs", [])
                        print(f"Got {len(pairs)} pairs from batch request.")
                        now = time.time() * 1000 # milliseconds
                        
                        older_tokens = {}
                        for pair in pairs:
                            created_at = pair.get("pairCreatedAt", now)
                            base_token = pair.get("baseToken", {}).get("address")
                            age_hours = (now - created_at) / (1000 * 3600)
                            
                            if age_hours >= 1.0:
                                older_tokens[base_token] = age_hours
                                
                        print(f"Found {len(older_tokens)} tokens older than 1 hour.")
                        for profile in data:
                            token_address = profile.get("tokenAddress")
                            if token_address in older_tokens:
                                links = [l for l in profile.get("links", []) if l.get("type") == "telegram"]
                                if links:
                                    print(f"OLDER TOKEN: {token_address} - Age: {older_tokens[token_address]:.2f}h - Telegram: {links[0]['url']}")
        except Exception as e:
            print("Error:", e)

asyncio.run(main())
