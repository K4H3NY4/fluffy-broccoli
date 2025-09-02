from flask import Flask, request, send_from_directory
from twilio.twiml.messaging_response import MessagingResponse
import os
import requests
from requests.auth import HTTPBasicAuth
from datetime import datetime
from google import genai
from PIL import Image
from io import BytesIO
import logging
import json

app = Flask(__name__)
logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')

# Gemini client
client = genai.Client(api_key="")

# Twilio Sandbox credentials
TWILIO_ACCOUNT_SID = ""
TWILIO_AUTH_TOKEN = ""

# Folder to save images
os.makedirs("images", exist_ok=True)

# Serve images statically so Twilio can access
@app.route("/images/<filename>")
def serve_image(filename):
    return send_from_directory("images", filename)

@app.route("/whatsapp", methods=["POST", "GET"])
def whatsapp():
    if request.method == "GET":
        return "✅ Webhook live!"

    # Dump full incoming message for debugging
    incoming_data = request.values.to_dict()
    logging.info("Incoming WhatsApp message data:")
    logging.info(json.dumps(incoming_data, indent=4))

    resp = MessagingResponse()
    user_msg = request.values.get("Body", "").strip()
    num_media = int(request.values.get("NumMedia", 0))

    # Text-only message
    if user_msg and num_media == 0:
        logging.info(f"Text-only message received: {user_msg}")
        resp.message(f"You said: {user_msg}")

    # Single image
    elif num_media == 1:
        media_url = request.values.get("MediaUrl0")
        logging.info(f"Received media URL: {media_url}")
        
        # Download image from Twilio
        r = requests.get(media_url, auth=HTTPBasicAuth(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN))
        r.raise_for_status()
        img_data = r.content
        logging.info(f"Downloaded image, {len(img_data)} bytes")

        # Save original image
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        original_filename = f"received_{timestamp}.jpg"
        original_path = os.path.join("images", original_filename)
        with open(original_path, "wb") as f:
            f.write(img_data)
        logging.info(f"✅ Original image saved as {original_path}")

        # Use the user text as prompt if provided, else default prompt
        prompt = user_msg if user_msg else "Suggest the best color and generate an image from the Dura Coat catalogue, cool theme."
        logging.info(f"Sending image to Gemini with prompt: {prompt}")

        # Open image for Gemini
        with Image.open(original_path) as image:
            response = client.models.generate_content(
                model="gemini-2.5-flash-image-preview",
                contents=[prompt, image],
            )

        # Save generated image
        for part in response.candidates[0].content.parts:
            if getattr(part, "inline_data", None):
                gen_timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
                gen_filename = f"generated_{gen_timestamp}.png"
                gen_path = os.path.join("images", gen_filename)
                with Image.open(BytesIO(part.inline_data.data)) as img:
                    img.save(gen_path)
                logging.info(f"✅ Generated image saved as {gen_path}")

                # Respond with the generated image
                msg = resp.message("✅ Here’s your processed image!")
                # Replace with your public ngrok or hosted URL
                public_url = f"https://e77b46d12bc9.ngrok-free.app/images/{gen_filename}"
                msg.media(public_url)
    
        

    # No media or multiple media
    else:
        logging.warning("No media or multiple images received")
        resp.message("⚠️ Please send exactly one image!")

    return str(resp)


if __name__ == "__main__":
    logging.info("Starting Flask server on port 5000...")
    app.run(host="0.0.0.0", port=5000)
