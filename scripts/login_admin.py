import asyncio
import os
from pathlib import Path
from telethon import TelegramClient
from telethon.sessions import StringSession

def get_env_vars(env_path: Path) -> dict:
    vars_dict = {}
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, val = line.split("=", 1)
                vars_dict[key.strip()] = val.strip()
    return vars_dict

async def main():
    print("=" * 50)
    print("TOOL ĐĂNG NHẬP SESSION ADMIN")
    print("=" * 50)
    
    env_path = Path(".env")
    env_vars = get_env_vars(env_path)
    
    api_id = env_vars.get("TELEGRAM_API_ID")
    api_hash = env_vars.get("TELEGRAM_API_HASH")
    
    if not api_id or not api_hash:
        print("❌ Lỗi: Không tìm thấy TELEGRAM_API_ID và TELEGRAM_API_HASH trong file .env")
        return
        
    phone = input("Nhập số điện thoại Admin (VD: +84...): ").strip()
    if not phone:
        return

    print("\n⏳ Đang kết nối tới Telegram...")
    client = TelegramClient(StringSession(), int(api_id), api_hash)
    await client.connect()
    
    if not await client.is_user_authorized():
        await client.send_code_request(phone)
        code = input("\n📩 Nhập mã OTP Telegram gửi về: ").strip()
        try:
            await client.sign_in(phone, code)
        except Exception as e:
            if "SessionPasswordNeededError" in str(type(e)):
                password = input("🔑 Nhập mật khẩu 2FA: ").strip()
                await client.sign_in(password=password)
            else:
                print(f"❌ Lỗi đăng nhập: {e}")
                return
    
    session_string = client.session.save()
    print("\n✅ Đăng nhập thành công!")
    
    # Save to .env
    lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
    new_lines = []
    found = False
    for line in lines:
        if line.startswith("ADMIN_SESSION_STRING="):
            new_lines.append(f"ADMIN_SESSION_STRING={session_string}")
            found = True
        else:
            new_lines.append(line)
    
    if not found:
        new_lines.append(f"ADMIN_SESSION_STRING={session_string}")
        
    env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    print("✅ Đã tự động lưu ADMIN_SESSION_STRING vào file .env!")
    print("⚠️ Bấm Ctrl+C để thoát tool lấy Session.")
    
    await client.disconnect()

if __name__ == "__main__":
    asyncio.run(main())
