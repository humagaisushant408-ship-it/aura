import asyncio
import websockets
import json
import random

async def simulate_hardware():
    uri = "ws://127.0.0.1:8000/ws"
    print("🤖 Starting Hardware Simulator (Simulating your friend's laptop)...")
    
    try:
        async with websockets.connect(uri, ping_interval=None, ping_timeout=None) as websocket:
            print("✅ Successfully linked hardware simulator to EMO backend server!")
            
            while True:
                # Simulate telemetry data from the robot body
                battery = random.randint(75, 98)
                temp = round(random.uniform(36.5, 39.2), 1)
                
                payload = {
                    "action": "hardware_telemetry",
                    "log": f"📊 [Hardware Body] Battery: {battery}% | CPU Temp: {temp}°C | Status: Nominal"
                }
                
                await websocket.send(json.dumps(payload))
                print(f"Sent telemetry: {payload['log']}")
                
                # Wait 5 seconds before sending the next telemetry update
                await asyncio.sleep(5)
                
    except Exception as e:
        print(f"❌ Connection error: {e}. Make sure your FastAPI server is running!")

if __name__ == "__main__":
    asyncio.run(simulate_hardware())