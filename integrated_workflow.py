import base64
import time
import requests
import cv2
import firebase_admin
from firebase_admin import credentials, storage
import os
import json
import subprocess
import tempfile
from datetime import datetime
import pyaudio
import wave
import threading

# ========== CONFIGURATION ==========
# D-ID API Configuration
D_ID_API_KEY = "dmlzaHdhYWdrQGdtYWlsLmNvbQ:ODx799FLYmjNsTsE4GX9m"
D_ID_BASE_URL = "https://api.d-id.com"

# ElevenLabs API Configuration
ELEVENLABS_API_KEY = "sk_32c1375cb315a01128b1f5026a6cfe8ba9715394c81fc6e0"

# Firebase Configuration
FIREBASE_CRED_PATH = r"C:\Users\gouth\Downloads\d-id-test-firebase-adminsdk-fbsvc-d4ff83f65b.json"
FIREBASE_STORAGE_BUCKET = "d-id-test.firebasestorage.app"

# ========== UTILITY FUNCTIONS ==========

def get_d_id_headers():
    """Get headers for D-ID API requests"""
    auth = base64.b64encode(D_ID_API_KEY.encode()).decode()
    return {
        "Authorization": f"Basic {auth}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }

def get_elevenlabs_headers():
    """Get headers for ElevenLabs API requests"""
    return {
        "xi-api-key": ELEVENLABS_API_KEY,
        "Content-Type": "application/json",
    }

def initialize_firebase():
    """Initialize Firebase and return bucket"""
    try:
        if not firebase_admin._apps:
            cred = credentials.Certificate(FIREBASE_CRED_PATH)
            firebase_admin.initialize_app(cred, {'storageBucket': FIREBASE_STORAGE_BUCKET})
        return storage.bucket()
    except Exception as e:
        print(f"❌ Firebase initialization failed: {e}")
        raise

def poll_status(endpoint, field="status", success="done", headers=None):
    """Poll status until completion"""
    if headers is None:
        headers = get_d_id_headers()
    
    while True:
        resp = requests.get(endpoint, headers=headers).json()
        status = resp.get(field)
        print(f"Status: {status}")
        if status == success:
            return resp
        if status in {"failed", "rejected", "error"}:
            raise RuntimeError(f"Process failed: {resp}")
        time.sleep(5)

def upload_to_firebase(local_path, bucket, file_type="video"):
    """Upload file to Firebase and return public URL"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    file_extension = os.path.splitext(local_path)[1]
    
    if file_type == "audio":
        blob_name = f"audio/{timestamp}_{os.path.basename(local_path)}"
        content_type = {
            '.mp3': 'audio/mpeg',
            '.wav': 'audio/wav',
            '.m4a': 'audio/mp4',
            '.aac': 'audio/aac'
        }.get(file_extension.lower(), 'audio/mpeg')
    else:
        blob_name = f"videos/{timestamp}_{os.path.basename(local_path)}"
        content_type = 'video/mp4'
    
    print(f"Uploading {local_path} to Firebase Storage...")
    blob = bucket.blob(blob_name)
    blob.upload_from_filename(local_path, content_type=content_type)
    blob.make_public()
    
    print(f"✅ Uploaded: {blob.public_url}")
    return blob.public_url

# ========== VOICE RECORDING CLASS ==========

class VoiceRecorder:
    def __init__(self):
        self.is_recording = False
        self.audio_frames = []
        self.audio = pyaudio.PyAudio()
        self.stream = None
        
        # Audio recording settings
        self.chunk = 1024
        self.format = pyaudio.paInt16
        self.channels = 1
        self.rate = 44100
        
    def start_recording(self):
        """Start recording audio from microphone"""
        if self.is_recording:
            print("Already recording!")
            return
            
        print("🎤 Starting recording... Press Enter to stop.")
        self.is_recording = True
        self.audio_frames = []
        
        self.stream = self.audio.open(
            format=self.format,
            channels=self.channels,
            rate=self.rate,
            input=True,
            frames_per_buffer=self.chunk
        )
        
        # Start recording in a separate thread
        self.recording_thread = threading.Thread(target=self._record_audio)
        self.recording_thread.start()
        
    def _record_audio(self):
        """Internal method to record audio frames"""
        while self.is_recording:
            try:
                data = self.stream.read(self.chunk, exception_on_overflow=False)
                self.audio_frames.append(data)
            except Exception as e:
                print(f"Error during recording: {e}")
                break
                
    def stop_recording(self, filename="recorded_voice.wav"):
        """Stop recording and save to file"""
        if not self.is_recording:
            print("Not currently recording!")
            return None
            
        print("⏹️ Stopping recording...")
        self.is_recording = False
        
        if self.recording_thread:
            self.recording_thread.join()
            
        if self.stream:
            self.stream.stop_stream()
            self.stream.close()
            
        # Save recorded audio to file
        with wave.open(filename, 'wb') as wf:
            wf.setnchannels(self.channels)
            wf.setsampwidth(self.audio.get_sample_size(self.format))
            wf.setframerate(self.rate)
            wf.writeframes(b''.join(self.audio_frames))
            
        print(f"✅ Recording saved as {filename}")
        return filename
        
    def cleanup(self):
        """Clean up audio resources"""
        if self.stream:
            self.stream.close()
        self.audio.terminate()

# ========== AUDIO EXTRACTION ==========

def extract_audio_from_video(video_path, output_path="extracted_voice.wav"):
    """Extract audio from video using ffmpeg"""
    try:
        print(f"🎵 Extracting audio from {video_path}...")
        cmd = [
            'ffmpeg', '-i', video_path, 
            '-vn', '-acodec', 'pcm_s16le', 
            '-ar', '44100', '-ac', '1', 
            output_path, '-y'
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode == 0:
            print(f"✅ Audio extracted successfully: {output_path}")
            return output_path
        else:
            print(f"❌ Audio extraction failed: {result.stderr}")
            return None
            
    except Exception as e:
        print(f"❌ Error extracting audio: {e}")
        return None

# ========== ELEVENLABS VOICE CLONING ==========

def upload_voice_to_elevenlabs(audio_file_path, voice_name, description="Custom voice clone"):
    """Upload audio to ElevenLabs for voice cloning"""
    if not os.path.exists(audio_file_path):
        print(f"❌ Audio file {audio_file_path} not found!")
        return None
        
    url = "https://api.elevenlabs.io/v1/voices/add"
    
    headers = {
        "xi-api-key": ELEVENLABS_API_KEY
    }
    
    # Prepare multipart form data
    with open(audio_file_path, 'rb') as audio_file:
        files = {
            'files': (os.path.basename(audio_file_path), audio_file, 'audio/wav')
        }
        
        data = {
            'name': voice_name,
            'description': description,
            'remove_background_noise': 'true'
        }
        
        print(f"📤 Uploading voice '{voice_name}' to ElevenLabs...")
        response = requests.post(url, headers=headers, files=files, data=data)
        
    if response.status_code == 200:
        result = response.json()
        voice_id = result.get('voice_id')
        print(f"✅ Voice cloned successfully!")
        print(f"   Voice ID: {voice_id}")
        print(f"   Voice Name: {result.get('name')}")
        return voice_id
    else:
        print(f"❌ Failed to clone voice. Status: {response.status_code}")
        print(f"Error: {response.text}")
        return None

def generate_speech_with_voice(voice_id, text, output_filename="generated_speech.mp3"):
    """Generate speech using cloned voice"""
    speech_url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    
    speech_headers = {
        "xi-api-key": ELEVENLABS_API_KEY,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg"
    }
    
    speech_data = {
        "text": text,
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {
            "stability": 0.7,
            "similarity_boost": 0.7
        }
    }
    
    print(f"🎵 Generating speech with cloned voice...")
    response = requests.post(speech_url, headers=speech_headers, json=speech_data)
    
    if response.status_code == 200:
        with open(output_filename, "wb") as f:
            f.write(response.content)
        print(f"✅ Speech generated: {output_filename}")
        return output_filename
    else:
        print(f"❌ Failed to generate speech. Status: {response.status_code}")
        print(f"Error: {response.text}")
        return None

# ========== D-ID AVATAR CREATION ==========

def create_consent_recording_helper():
    """Interactive helper for recording consent video"""
    print("\n🎯 CONSENT VIDEO RECORDING HELPER")
    print("="*60)
    
    # Get the latest consent text file
    consent_files = [f for f in os.listdir('.') if f.startswith('consent_text_')]
    if consent_files:
        latest_consent = max(consent_files, key=os.path.getctime)
        print(f"📄 Found consent text file: {latest_consent}")
        
        with open(latest_consent, 'r', encoding='utf-8') as f:
            consent_text = f.read()
        
        print("\n" + "="*80)
        print("🎯 READ THIS EXACT TEXT IN YOUR VIDEO:")
        print("="*80)
        print(consent_text)
        print("="*80)
    else:
        print("❌ No consent text file found. Run the workflow first to generate one.")
        return
    
    print("\n📋 RECORDING CHECKLIST:")
    print("□ Find a completely quiet room")
    print("□ Turn off all fans, AC, and background noise")
    print("□ Use good lighting (face clearly visible)")
    print("□ Position camera at eye level")
    print("□ Test your microphone quality")
    print("□ Practice reading the text once")
    
    input("\nPress Enter when you've completed the checklist...")
    
    print("\n🎬 RECORDING INSTRUCTIONS:")
    print("1. Start recording")
    print("2. Look directly at the camera")
    print("3. Read the text SLOWLY and CLEARLY")
    print("4. Don't add 'um', 'uh', or extra words")
    print("5. Pronounce every word distinctly")
    print("6. Stop recording immediately after finishing")
    
    print("\n⚠️ COMMON MISTAKES TO AVOID:")
    print("- Speaking too fast")
    print("- Adding extra words or greetings")
    print("- Poor audio quality")
    print("- Background noise")
    print("- Mispronouncing words")
    
    print("\n✅ When your video is ready, use it in the main workflow.")

def validate_consent_audio(video_path, expected_text):
    """Extract and validate audio from consent video"""
    try:
        # Extract audio from video
        audio_path = "temp_consent_audio.wav"
        cmd = [
            'ffmpeg', '-i', video_path, 
            '-vn', '-acodec', 'pcm_s16le', 
            '-ar', '16000', '-ac', '1', 
            audio_path, '-y'
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            print("❌ Could not extract audio for validation")
            return False
        
        print("✅ Audio extracted for validation")
        print("📝 Manual validation required:")
        print("1. Play the extracted audio file")
        print("2. Compare with the expected text")
        print("3. Ensure every word is clearly audible")
        
        # Clean up
        if os.path.exists(audio_path):
            os.remove(audio_path)
        
        return True
        
    except Exception as e:
        print(f"❌ Audio validation failed: {e}")
        return False

def retry_consent_with_guidance():
    """Provide detailed guidance for consent video recording"""
    create_consent_recording_helper()

def create_consent_video(bucket):
    """Handle consent video creation process"""
    name = input("Enter name for the new avatar: ")
    
    # Create consent
    print("\n📌 Creating consent...")
    r = requests.post(f"{D_ID_BASE_URL}/consents", headers=get_d_id_headers(), json={"language": "english"})
    r.raise_for_status()
    consent = r.json()
    consent_id = consent["id"]
    consent_text = consent["text"]
    
    # Replace [user name] with actual name
    final_consent_text = consent_text.replace("[user name]", name)
    
    # Display consent text clearly
    print("\n" + "="*80)
    print("🎯 CONSENT TEXT - READ EXACTLY AS WRITTEN:")
    print("="*80)
    print(final_consent_text)
    print("="*80)
    print("📝 CRITICAL REQUIREMENTS:")
    print("- Read EVERY WORD exactly as shown above")
    print("- Speak clearly and slowly")
    print("- Record in a quiet environment with NO background noise")
    print("- Use good lighting and look directly at camera")
    print("- Duration should be 10-30 seconds")
    print("- DO NOT paraphrase or change any words")
    print("="*80)
    
    # Save consent text to file for reference
    consent_file = f"consent_text_{consent_id}.txt"
    with open(consent_file, 'w', encoding='utf-8') as f:
        f.write(final_consent_text)
    print(f"📄 Consent text saved to: {consent_file}")
    
    # Multiple attempts for consent video
    max_attempts = 3
    for attempt in range(max_attempts):
        print(f"\n📹 Consent Video Attempt {attempt + 1}/{max_attempts}")
        
        if attempt > 0:
            print("\n🔧 PREVIOUS ATTEMPT FAILED - Try these improvements:")
            print("- Speak even more slowly and clearly")
            print("- Ensure complete silence (no background noise)")
            print("- Check microphone is working properly")
            print("- Read each word distinctly")
            print("- Don't rush through the text")
        
        input("\nPress Enter when you have recorded your consent video...")
        consent_video_path = input("Enter path to your consent video: ").strip().strip('"')
        
        if not os.path.exists(consent_video_path):
            print("❌ File not found!")
            continue
        
        # Check video duration
        try:
            cap = cv2.VideoCapture(consent_video_path)
            fps = cap.get(cv2.CAP_PROP_FPS)
            frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
            duration = frame_count / fps if fps > 0 else 0
            cap.release()
            
            print(f"📊 Consent video duration: {duration:.1f}s")
            
            if duration < 8:
                print("⚠️ Video is too short - you may be speaking too fast")
                continue
            elif duration > 45:
                print("⚠️ Video is too long - try to speak more concisely")
                continue
            else:
                print("✅ Duration looks appropriate")
            
        except Exception as e:
            print(f"⚠️ Could not check video duration: {e}")
        
        # Upload consent video
        consent_url = upload_to_firebase(consent_video_path, bucket)
        
        # Submit consent and test
        print("📌 Submitting consent...")
        r = requests.post(
            f"{D_ID_BASE_URL}/consents/{consent_id}",
            headers=get_d_id_headers(),
            json={"name": name, "source_url": consent_url}
        )
        r.raise_for_status()
        
        print("⏳ Waiting for consent verification...")
        try:
            poll_status(f"{D_ID_BASE_URL}/consents/{consent_id}")
            print("✅ Consent verified!")
            return consent_id, name
        except RuntimeError as e:
            print(f"❌ Attempt {attempt + 1} failed: {e}")
            if attempt < max_attempts - 1:
                print("🔄 Trying again...")
                continue
            else:
                print("\n❌ All attempts failed. Please:")
                print("1. Use a professional microphone")
                print("2. Record in a sound-proof environment")
                print("3. Speak very slowly and clearly")
                print("4. Ensure perfect pronunciation")
                print(f"5. Reference the saved consent text: {consent_file}")
                return None, None

def create_new_avatar(bucket):
    """Create a brand new avatar"""
    consent_id, name = create_consent_video(bucket)
    if not consent_id:
        return None
    
    # Get training video
    print("\n📹 Training Video Requirements:")
    print("- Duration: 60-300 seconds (1-5 minutes)")
    print("- Clear video and audio quality")
    print("- Natural speech and head movements")
    print("- Good lighting")
    
    training_video_path = input("\nEnter path to your training video: ").strip().strip('"')
    
    if not os.path.exists(training_video_path):
        print("❌ Training video not found!")
        return None
    
    # Check duration
    try:
        cap = cv2.VideoCapture(training_video_path)
        fps = cap.get(cv2.CAP_PROP_FPS)
        frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
        duration = frame_count / fps if fps > 0 else 0
        cap.release()
        
        print(f"📊 Duration: {duration:.1f}s ({duration/60:.1f} min)")
        
        if duration < 60:
            print("⚠️ Video might be too short")
        elif duration > 300:
            print("⚠️ Video might be too long")
        else:
            print("✅ Duration looks good")
            
    except Exception as e:
        print(f"⚠️ Could not check duration: {e}")
    
    # Upload training video
    training_url = upload_to_firebase(training_video_path, bucket)
    
    # Try different endpoints based on what's available
    print("\n📌 Creating avatar...")
    
    # First try scenes/avatars endpoint
    try:
        print("🎯 Trying scenes/avatars endpoint...")
        r = requests.post(
            f"{D_ID_BASE_URL}/scenes/avatars",
            headers=get_d_id_headers(),
            json={
                "name": name,
                "consent_id": consent_id,
                "source_url": training_url,
                "persist": True,
                "show": True,
            }
        )
        r.raise_for_status()
        avatar = r.json()
        avatar_id = avatar["id"]
        endpoint_type = "scenes/avatars"
        
        print("⏳ Processing avatar (this may take several minutes)...")
        poll_status(f"{D_ID_BASE_URL}/scenes/avatars/{avatar_id}")
        
        print(f"🎉 Avatar '{name}' created successfully!")
        print(f"📝 Avatar ID: {avatar_id}")
        return avatar_id
        
    except requests.exceptions.HTTPError as e:
        if e.response.status_code == 403:
            print("⚠️ scenes/avatars endpoint not available, trying clips/presenters...")
            
            # Try clips/presenters endpoint
            try:
                r = requests.post(
                    f"{D_ID_BASE_URL}/clips/presenters",
                    headers=get_d_id_headers(),
                    json={
                        "name": name,
                        "consent_id": consent_id,
                        "source_url": training_url,
                    }
                )
                r.raise_for_status()
                presenter = r.json()
                presenter_id = presenter.get("presenter_id") or presenter.get("id")
                
                print("⏳ Processing presenter (this may take several minutes)...")
                poll_status(f"{D_ID_BASE_URL}/clips/presenters/{presenter_id}")
                
                print(f"🎉 Presenter '{name}' created successfully!")
                print(f"📝 Presenter ID: {presenter_id}")
                return presenter_id
                
            except requests.exceptions.HTTPError as e2:
                if e2.response.status_code == 403:
                    print("❌ Both avatar creation endpoints are not available with your current subscription.")
                    print("💡 Please upgrade your D-ID subscription or contact support for access to avatar creation.")
                    print("🔧 For now, you can use existing avatars or create them through the D-ID web interface.")
                    return None
                else:
                    raise e2
        else:
            raise e

def list_my_avatars():
    """Get list of user's avatars"""
    print("\n📋 Fetching your avatars...")
    all_avatars = []
    
    # Check scenes/avatars endpoint
    try:
        print("🔍 Checking scenes/avatars...")
        r = requests.get(f"{D_ID_BASE_URL}/scenes/avatars", headers=get_d_id_headers())
        r.raise_for_status()
        response_data = r.json()
        
        if isinstance(response_data, dict):
            if 'avatars' in response_data:
                avatars = response_data['avatars']
            elif 'data' in response_data:
                avatars = response_data['data']
            else:
                avatars = [response_data] if response_data else []
        elif isinstance(response_data, list):
            avatars = response_data
        else:
            avatars = []
        
        for avatar in avatars:
            if isinstance(avatar, dict):
                avatar['endpoint_type'] = 'scenes/avatars'
                all_avatars.append(avatar)
        
        print(f"✅ Found {len(avatars)} avatars in scenes/avatars")
        
    except Exception as e:
        print(f"⚠️ Failed to fetch from scenes/avatars: {e}")
    
    # Check clips/presenters endpoint
    try:
        print("🔍 Checking clips/presenters...")
        r = requests.get(f"{D_ID_BASE_URL}/clips/presenters", headers=get_d_id_headers())
        r.raise_for_status()
        response_data = r.json()
        
        if isinstance(response_data, dict):
            if 'presenters' in response_data:
                presenters = response_data['presenters']
            elif 'data' in response_data:
                presenters = response_data['data']
            else:
                presenters = [response_data] if response_data else []
        elif isinstance(response_data, list):
            presenters = response_data
        else:
            presenters = []
        
        for presenter in presenters:
            if isinstance(presenter, dict):
                presenter['endpoint_type'] = 'clips/presenters'
                if 'presenter_id' in presenter:
                    presenter['id'] = presenter['presenter_id']
                all_avatars.append(presenter)
        
        print(f"✅ Found {len(presenters)} presenters in clips/presenters")
        
    except Exception as e:
        print(f"⚠️ Failed to fetch from clips/presenters: {e}")
    
    if not all_avatars:
        print("❌ No avatars found in any endpoint.")
        return []
    
    print(f"\n🎭 Found {len(all_avatars)} total avatar(s):")
    print("-" * 80)
    
    for i, avatar in enumerate(all_avatars, 1):
        name = avatar.get('name', 'Unnamed')
        avatar_id = avatar.get('id', 'No ID')
        status = avatar.get('status', 'unknown')
        endpoint_type = avatar.get('endpoint_type', 'unknown')
        created = avatar.get('created_at', 'Unknown')
        if created != 'Unknown' and len(created) > 10:
            created = created[:10]
        
        status_emoji = "✅" if status == "done" else "⚠️"
        print(f"{i}. {name}")
        print(f"   ID: {avatar_id}")
        print(f"   Status: {status_emoji} {status}")
        print(f"   Type: {endpoint_type}")
        print(f"   Created: {created}")
        print("-" * 80)
    
    return all_avatars

def select_avatar(avatars):
    """Let user select an avatar"""
    ready_avatars = [a for a in avatars if a.get('status') == 'done']
    
    if not ready_avatars:
        print("❌ No ready avatars found!")
        return None, None
    
    print(f"\n✅ Ready avatars ({len(ready_avatars)}):")
    for i, avatar in enumerate(ready_avatars, 1):
        endpoint_type = avatar.get('endpoint_type', 'unknown')
        print(f"{i}. {avatar['name']} (ID: {avatar['id']}) [{endpoint_type}]")
    
    while True:
        try:
            choice = input(f"\nSelect avatar (1-{len(ready_avatars)}): ").strip()
            idx = int(choice) - 1
            if 0 <= idx < len(ready_avatars):
                selected = ready_avatars[idx]
                print(f"✅ Selected: {selected['name']} ({selected.get('endpoint_type')})")
                return selected['id'], selected.get('endpoint_type')
            else:
                print(f"❌ Enter number 1-{len(ready_avatars)}")
        except ValueError:
            print("❌ Enter a valid number")

# ========== FINAL TALKING VIDEO CREATION ==========

def create_talking_video_with_avatar(avatar_id, endpoint_type, audio_url, bucket):
    """Create a talking video with the specified avatar using the audio"""
    print(f"\n🎬 Creating talking video with avatar ID: {avatar_id}")
    print(f"📍 Using endpoint type: {endpoint_type}")
    
    # Use different payloads based on endpoint type
    if endpoint_type == "clips/presenters":
        print("🎯 Using Clips API for custom presenter...")
        payload = {
            "presenter_id": avatar_id,
            "script": {
                "type": "audio",
                "audio_url": audio_url
            }
        }
        api_endpoint = f"{D_ID_BASE_URL}/clips"
        
    else:
        print("🎯 Using Custom Avatar with Scenes API...")
        payload = {
            "avatar_id": avatar_id,
            "script": {
                "type": "audio",
                "audio_url": audio_url
            },
            "config": {
                "stitch": True,
                "fluent": False,
            }
        }
        api_endpoint = f"{D_ID_BASE_URL}/scenes"
    
    print(f"\n📤 Sending request to D-ID:")
    print(f"   Avatar ID: {avatar_id}")
    print(f"   Endpoint: {api_endpoint}")
    print(f"   Audio URL: {audio_url}")
    
    print(f"\n📌 Generating talking video using {endpoint_type}...")
    try:
        r = requests.post(
            api_endpoint,
            headers=get_d_id_headers(),
            json=payload
        )
        
        print(f"📋 D-ID Response Status: {r.status_code}")
        
        if r.status_code != 201:
            print(f"❌ Unexpected status code: {r.status_code}")
            print(f"Response: {r.text}")
            return None
        
        talk_response = r.json()
        print(f"📋 API Response: {talk_response}")
        
        # Get the ID field (different for different endpoints)
        if endpoint_type == "clips/presenters":
            talk_id = talk_response.get("id") or talk_response.get("clip_id")
            status_endpoint = f"{D_ID_BASE_URL}/clips/{talk_id}"
        elif api_endpoint.endswith("/scenes"):
            talk_id = talk_response["id"]
            status_endpoint = f"{D_ID_BASE_URL}/scenes/{talk_id}"
        else:
            talk_id = talk_response["id"]
            status_endpoint = f"{D_ID_BASE_URL}/talks/{talk_id}"
        
        print(f"📝 Processing ID: {talk_id}")
        print("⏳ Processing video...")
        
        result = poll_status(status_endpoint)
        print(f"📋 Final Result: {result}")
        
        video_url = result.get("result_url")
        if video_url:
            print(f"\n🎉 SUCCESS! Your video is ready!")
            print(f"🔗 Watch here: {video_url}")
            return video_url
        else:
            print("❌ No video URL returned")
            print(f"Full result: {result}")
            return None
            
    except Exception as e:
        print(f"❌ Failed to create talking video: {e}")
        if hasattr(e, 'response'):
            try:
                error_details = e.response.json()
                print(f"Error details: {error_details}")
            except:
                print(f"Error response: {e.response.text}")
        return None

# ========== MAIN INTEGRATED WORKFLOW ==========

def integrated_workflow():
    """Main integrated workflow function"""
    print("🚀 INTEGRATED D-ID + ELEVENLABS WORKFLOW")
    print("=" * 60)
    
    # Step 1: Initialize Firebase
    print("\n📁 Step 1: Initializing Firebase...")
    try:
        bucket = initialize_firebase()
        print("✅ Firebase initialized successfully!")
    except Exception as e:
        print(f"❌ Firebase initialization failed: {e}")
        return
    
    # Step 2: Avatar Selection
    print("\n📋 Step 2: Avatar Selection")
    
    avatar_choice = input("Do you want to (1) Create new avatar or (2) Use existing avatar? Enter 1 or 2: ").strip()
    
    if avatar_choice == "1":
        print("\n🆕 Creating new avatar...")
        avatar_id = create_new_avatar(bucket)
        if not avatar_id:
            print("❌ Avatar creation failed!")
            print("🔄 Falling back to existing avatars...")
            avatars = list_my_avatars()
            if not avatars:
                print("❌ No avatars found!")
                return
            avatar_id, endpoint_type = select_avatar(avatars)
            if not avatar_id:
                print("❌ No avatar selected!")
                return
        else:
            endpoint_type = "clips/presenters"  # New avatars use clips endpoint
    else:
        print("\n📋 Using existing avatar...")
        avatars = list_my_avatars()
        if not avatars:
            print("❌ No avatars found!")
            print("💡 SOLUTION: Contact D-ID support or use their web interface to create avatars")
            return
        
        avatar_id, endpoint_type = select_avatar(avatars)
        if not avatar_id:
            print("❌ No avatar selected!")
            return
    
    # Step 3: Audio Extraction
    print("\n🎵 Step 3: Audio Extraction")
    print("Provide a sample video with voice for voice cloning.")
    
    sample_video_path = input("Enter path to your sample video with voice: ").strip().strip('"')
    
    if not os.path.exists(sample_video_path):
        print("❌ Sample video not found!")
        return
    
    # Extract audio using ffmpeg
    extracted_audio_path = extract_audio_from_video(sample_video_path)
    if not extracted_audio_path:
        print("❌ Audio extraction failed!")
        return
    
    # Step 4: Voice Cloning with ElevenLabs
    print("\n🎤 Step 4: Voice Cloning with ElevenLabs")
    
    voice_name = input("Enter a name for your cloned voice: ").strip()
    if not voice_name:
        voice_name = "My Cloned Voice"
    
    voice_description = input("Enter description for the voice (optional): ").strip()
    if not voice_description:
        voice_description = "Voice clone created via integrated workflow"
    
    # Upload to ElevenLabs for voice cloning
    voice_id = upload_voice_to_elevenlabs(extracted_audio_path, voice_name, voice_description)
    if not voice_id:
        print("❌ Voice cloning failed!")
        return
    
    # Step 5: Script to Speech
    print("\n📝 Step 5: Script to Speech")
    print("Enter the text you want the avatar to speak:")
    
    script_text = input("Enter your script: ").strip()
    if not script_text:
        script_text = "Hello! This is a test of the integrated workflow with voice cloning and avatar generation."
    
    # Generate speech with cloned voice
    generated_speech_path = generate_speech_with_voice(voice_id, script_text)
    if not generated_speech_path:
        print("❌ Speech generation failed!")
        return
    
    # Step 6: Upload Generated Speech to Firebase
    print("\n📤 Step 6: Uploading Generated Speech to Firebase")
    
    speech_url = upload_to_firebase(generated_speech_path, bucket, file_type="audio")
    if not speech_url:
        print("❌ Speech upload failed!")
        return
    
    # Step 7: Final Talking Video
    print("\n🎬 Step 7: Creating Final Talking Video")
    
    # Determine endpoint type for the avatar
    if 'endpoint_type' not in locals():
        # Verify avatar to get endpoint type
        try:
            r = requests.get(f"{D_ID_BASE_URL}/scenes/avatars/{avatar_id}", headers=get_d_id_headers())
            if r.status_code == 200:
                endpoint_type = "scenes/avatars"
            else:
                r = requests.get(f"{D_ID_BASE_URL}/clips/presenters/{avatar_id}", headers=get_d_id_headers())
                if r.status_code == 200:
                    endpoint_type = "clips/presenters"
                else:
                    print("❌ Could not determine avatar endpoint type!")
                    return
        except Exception as e:
            print(f"❌ Error determining endpoint type: {e}")
            return
    
    # Create the final talking video
    final_video_url = create_talking_video_with_avatar(avatar_id, endpoint_type, speech_url, bucket)
    
    if final_video_url:
        print("\n" + "="*80)
        print("🎉 WORKFLOW COMPLETED SUCCESSFULLY!")
        print("="*80)
        print(f"🔗 Final Video URL: {final_video_url}")
        print("="*80)
        
        # Clean up temporary files
        try:
            if os.path.exists(extracted_audio_path):
                os.remove(extracted_audio_path)
            if os.path.exists(generated_speech_path):
                os.remove(generated_speech_path)
            print("🧹 Temporary files cleaned up.")
        except Exception as e:
            print(f"⚠️ Could not clean up temporary files: {e}")
    else:
        print("❌ Final video creation failed!")

def test_api_keys():
    """Test if API keys are valid and check available endpoints"""
    print("🔑 Testing API keys and available endpoints...")
    
    # Test D-ID API and check available endpoints
    available_endpoints = []
    
    # Test scenes/avatars endpoint
    try:
        r = requests.get(f"{D_ID_BASE_URL}/scenes/avatars", headers=get_d_id_headers())
        if r.status_code == 200:
            print("✅ scenes/avatars endpoint available")
            available_endpoints.append("scenes/avatars")
        elif r.status_code == 403:
            print("⚠️ scenes/avatars endpoint not available (403)")
        else:
            print(f"⚠️ scenes/avatars returned status {r.status_code}")
    except Exception as e:
        print(f"❌ scenes/avatars test failed: {e}")
    
    # Test clips/presenters endpoint
    try:
        r = requests.get(f"{D_ID_BASE_URL}/clips/presenters", headers=get_d_id_headers())
        if r.status_code == 200:
            print("✅ clips/presenters endpoint available")
            available_endpoints.append("clips/presenters")
        elif r.status_code == 403:
            print("⚠️ clips/presenters endpoint not available (403)")
        else:
            print(f"⚠️ clips/presenters returned status {r.status_code}")
    except Exception as e:
        print(f"❌ clips/presenters test failed: {e}")
    
    # Test consents endpoint
    try:
        r = requests.post(f"{D_ID_BASE_URL}/consents", headers=get_d_id_headers(), json={"language": "english"})
        if r.status_code == 201:
            print("✅ consents endpoint available")
            available_endpoints.append("consents")
            # Clean up the test consent
            consent_id = r.json().get("id")
            if consent_id:
                requests.delete(f"{D_ID_BASE_URL}/consents/{consent_id}", headers=get_d_id_headers())
        elif r.status_code == 403:
            print("⚠️ consents endpoint not available (403)")
        else:
            print(f"⚠️ consents returned status {r.status_code}")
    except Exception as e:
        print(f"❌ consents test failed: {e}")
    
    if not available_endpoints:
        print("❌ No D-ID endpoints available. Please check your API key and subscription.")
        return False
    else:
        print(f"✅ D-ID API key is valid. Available endpoints: {', '.join(available_endpoints)}")
    
    # Test ElevenLabs API
    try:
        r = requests.get("https://api.elevenlabs.io/v1/voices", headers=get_elevenlabs_headers())
        if r.status_code == 200:
            print("✅ ElevenLabs API key is valid")
        else:
            print(f"❌ ElevenLabs API key issue. Status: {r.status_code}")
            return False
    except Exception as e:
        print(f"❌ ElevenLabs API test failed: {e}")
        return False
    
    return True

def main():
    """Main menu function"""
    print("🎭 INTEGRATED D-ID + ELEVENLABS WORKFLOW")
    print("=" * 50)
    
    if not D_ID_API_KEY or not ELEVENLABS_API_KEY:
        print("❌ Please set your API keys in the script.")
        return
    
    # Test API keys before proceeding
    if not test_api_keys():
        print("\n❌ API key validation failed. Please check your keys.")
        return
    
    # Main menu
    print("\nWhat would you like to do?")
    print("1. 🚀 Run Complete Integrated Workflow")
    print("2. 📋 List my existing avatars")
    print("3. 🎬 Create video with existing avatar")
    print("4. 🆕 Create new avatar")
    print("5. 🎤 Record and clone voice")
    print("6. 🎵 Generate speech with existing voice")
    print("7. 🔧 Show consent recording guidance")
    print("8. ❌ Exit")
    
    while True:
        choice = input("\nEnter your choice (1-8): ").strip()
        
        if choice == "1":
            # Run complete integrated workflow
            integrated_workflow()
            break
            
        elif choice == "2":
            # List avatars
            bucket = initialize_firebase()
            avatars = list_my_avatars()
            if avatars:
                input("\nPress Enter to continue...")
            continue
            
        elif choice == "3":
            # Use existing avatar
            bucket = initialize_firebase()
            avatars = list_my_avatars()
            if not avatars:
                print("❌ No avatars found. Create one first!")
                continue
                
            avatar_id, endpoint_type = select_avatar(avatars)
            if avatar_id:
                # Get audio file for talking video
                audio_path = input("Enter path to audio file: ").strip().strip('"')
                if os.path.exists(audio_path):
                    audio_url = upload_to_firebase(audio_path, bucket, file_type="audio")
                    create_talking_video_with_avatar(avatar_id, endpoint_type, audio_url, bucket)
                else:
                    print("❌ Audio file not found!")
            break
            
        elif choice == "4":
            # Create new avatar
            bucket = initialize_firebase()
            avatar_id = create_new_avatar(bucket)
            if avatar_id:
                print("\n🎬 Avatar created successfully!")
            break
            
        elif choice == "5":
            # Record and clone voice
            recorder = VoiceRecorder()
            try:
                voice_name = input("Enter a name for your voice clone: ").strip()
                if not voice_name:
                    voice_name = "My Custom Voice"
                    
                description = input("Enter a description (optional): ").strip()
                if not description:
                    description = "Custom voice clone created via API"
                
                print("🎤 Starting voice recording...")
                recorder.start_recording()
                input("Press Enter to stop recording...")
                
                audio_file = recorder.stop_recording()
                if audio_file:
                    voice_id = upload_voice_to_elevenlabs(audio_file, voice_name, description)
                    if voice_id:
                        print(f"✅ Voice cloned successfully! Voice ID: {voice_id}")
                    else:
                        print("❌ Voice cloning failed!")
            finally:
                recorder.cleanup()
            break
            
        elif choice == "6":
            # Generate speech with existing voice
            voice_id = input("Enter voice ID: ").strip()
            text = input("Enter text to convert to speech: ").strip()
            if voice_id and text:
                generate_speech_with_voice(voice_id, text)
            else:
                print("❌ Please provide both voice ID and text!")
            break
            
        elif choice == "7":
            # Show consent guidance
            retry_consent_with_guidance()
            input("\nPress Enter to continue...")
            continue
            
        elif choice == "8":
            # Exit
            print("👋 Goodbye!")
            break
            
        else:
            print("❌ Invalid choice. Please enter 1-8.")

if __name__ == "__main__":
    main()