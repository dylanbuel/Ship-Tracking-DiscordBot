import asyncio
import websockets
import json
import time
from discord_webhook import DiscordWebhook

AIS_NAV_STATUS =[
    "underway using engine",
    "at anchor",
    "not under command",
    "restricted maneuverability",
    "constrained by her draught",
    "moored",
    "aground",
    "engaged in fishing",
    "underway sailing",
    "reserved for HSC",
    "reserved for WIG",
    "power-driven vessel towing astern",
    "power-driven vessel pushing ahead or towing alongside",
    "reserved",
    "Search and Rescue / Man Overboard",
    "undefined"]

def getconfig():
    with open("config.json", 'r') as file:
        return json.load(file)

def getdiscordtimestamp():
    return f"<t:{round(time.time())}:f>"

async def run_bot(config):
    print("Setting up Discord webhooks")
    startup_message = "# Where is Capy \n"
    pos_printtext = "Waiting for PositionReport"
    static_printtext = "Waiting for ShipStaticData"
    text_print = startup_message + pos_printtext + "\n" + static_printtext
    
    discord_webhook = DiscordWebhook(url=config["WEB_HOOK"], content=text_print)
    discord_webhook.execute()

    retry_delay = 1
    max_delay = 300

    while True:
        try:
            print(f"Connecting to AIS stream...")
            async with websockets.connect("wss://stream.aisstream.io/v0/stream") as websocket:
                print("Connected successfully!")
                retry_delay = 1  # Reset delay on successful connection
                
                subscribe_message = {
                    "APIKey": config["API_KEY"],
                    "BoundingBoxes": [[[-90, -180], [90, 180]]],
                    "FiltersShipMMSI": config["SHIP_MMSI"],
                }

                await websocket.send(json.dumps(subscribe_message))
                print("Subscription message sent. Waiting for data...")

                async for message_json in websocket:
                    message = json.loads(message_json)
                    message_type = message.get("MessageType")

                    if message_type == "PositionReport":
                        ais_message = message['Message']['PositionReport']
                        pos_printtext = f"{getdiscordtimestamp()} **ShipId:** {ais_message['UserID']} **Status:** {AIS_NAV_STATUS[ais_message['NavigationalStatus']]} **Latitude:** {ais_message['Latitude']} **Longitude:** {ais_message['Longitude']}"
                        print(pos_printtext)
                        pos_printtext = pos_printtext + "\n" + f"https://www.google.com/maps/place/@{ais_message['Latitude']},{ais_message['Longitude']},12.96z"
                    elif message_type == "ShipStaticData":
                        ais_message = message['Message']['ShipStaticData']
                        static_printtext = f"{getdiscordtimestamp()} **Name:** {ais_message['Name']} **Destination:** {ais_message['Destination']} **ETA:** {ais_message['Eta']['Month']}/{ais_message['Eta']['Day']} {ais_message['Eta']['Hour']:02d}:{ais_message['Eta']['Minute']:02d}"
                        print(static_printtext)
                    else:
                        print(f"Received other message: {message}")

                    text_print = startup_message + pos_printtext + "\n" + static_printtext
                    discord_webhook.content = text_print
                    discord_webhook.edit()

        except (websockets.exceptions.ConnectionClosed, OSError, Exception) as e:
            print(f"Connection error: {e}")
            print(f"Retrying in {retry_delay} seconds...")
            await asyncio.sleep(retry_delay)
            retry_delay = min(retry_delay * 2, max_delay)

if __name__ == "__main__":
    config = getconfig()
    try:
        asyncio.run(run_bot(config))
    except KeyboardInterrupt:
        print("\nBot stopped by user.")
