# Integrated D-ID + ElevenLabs Workflow

This is a complete end-to-end pipeline that combines D-ID avatar creation with ElevenLabs voice cloning to create talking videos with custom avatars and cloned voices.

## 🚀 Complete Workflow

1. **Firebase Initialization** - Must have correct credentials JSON
2. **Consent Process** - D-ID provides consent text, user records video reading it → uploads to Firebase → verified
3. **Avatar Creation** - User provides training video (1-5 mins), uploaded to Firebase → D-ID processes → new avatar created
4. **Audio Extraction** - User provides sample video with voice, ffmpeg extracts audio → extracted_voice.wav
5. **Voice Cloning** - Audio uploaded to ElevenLabs → cloned voice created
6. **Script to Speech** - User enters text, ElevenLabs generates .mp3 speech file with cloned voice
7. **Final Talking Video** - .mp3 uploaded to Firebase, D-ID generates talking video with avatar speaking cloned voice

## 📋 Prerequisites

### Required Software
- Python 3.7+
- FFmpeg (for audio extraction)
- Microphone access (for voice recording)

### Required API Keys
- D-ID API Key
- ElevenLabs API Key
- Firebase credentials JSON file

### Required Accounts
- D-ID account (https://d-id.com)
- ElevenLabs account (https://elevenlabs.io)
- Firebase project with Storage enabled

## 🛠️ Installation

1. **Install Python dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Install FFmpeg:**
   - **Windows:** Download from https://ffmpeg.org/download.html
   - **macOS:** `brew install ffmpeg`
   - **Linux:** `sudo apt install ffmpeg`

3. **Configure API Keys:**
   Edit the configuration section in `integrated_workflow.py`:
   ```python
   # D-ID API Configuration
   D_ID_API_KEY = "your_d_id_api_key_here"
   
   # ElevenLabs API Configuration
   ELEVENLABS_API_KEY = "your_elevenlabs_api_key_here"
   
   # Firebase Configuration
   FIREBASE_CRED_PATH = r"path/to/your/firebase-credentials.json"
   FIREBASE_STORAGE_BUCKET = "your-firebase-bucket-name"
   ```

## 🎯 Usage

### Option 1: Complete Integrated Workflow
Run the complete pipeline from start to finish:
```bash
python integrated_workflow.py
```
Then select option `1` from the menu.

### Option 2: Individual Components
You can also use individual features:

- **List existing avatars** - Option `2`
- **Create video with existing avatar** - Option `3`
- **Create new avatar** - Option `4`
- **Record and clone voice** - Option `5`
- **Generate speech with existing voice** - Option `6`

## 📁 File Structure

```
integrated_workflow.py  # Main integrated workflow script
requirements.txt        # Python dependencies
README.md              # This file
d-id.txt              # Original D-ID API code
elevel.txt            # Original ElevenLabs API code
```

## 🔧 Configuration Details

### D-ID API Setup
1. Sign up at https://d-id.com
2. Get your API key from the dashboard
3. The script uses both `/scenes/avatars` and `/clips/presenters` endpoints

### ElevenLabs API Setup
1. Sign up at https://elevenlabs.io
2. Get your API key from the dashboard
3. The script uses voice cloning and text-to-speech features

### Firebase Setup
1. Create a Firebase project
2. Enable Storage
3. Download service account credentials JSON
4. Update the bucket name in the configuration

## 🎬 Video Requirements

### Consent Video
- Clear audio and video
- Read consent text exactly as provided
- Replace `[user name]` with your actual name
- Speak clearly in a quiet environment

### Training Video (1-5 minutes)
- Duration: 60-300 seconds
- Clear video and audio quality
- Natural speech and head movements
- Good lighting
- No background noise

### Sample Video for Voice Cloning
- Clear speech audio
- Minimal background noise
- At least 30 seconds of speech
- Natural speaking voice

## 🎵 Audio Requirements

### For Voice Cloning
- WAV format (automatically converted from video)
- 44.1kHz sample rate
- Mono channel
- Clear speech without background noise

### Generated Speech
- MP3 format
- Uses ElevenLabs multilingual model
- Optimized for lip-sync with D-ID avatars

## 🔄 Workflow Steps in Detail

### Step 1: Firebase Initialization
- Validates Firebase credentials
- Initializes storage bucket connection
- Required for all file uploads

### Step 2: Consent Process
- D-ID generates consent text
- User records video reading consent
- Video uploaded to Firebase
- D-ID verifies consent

### Step 3: Avatar Creation
- User provides training video
- Video uploaded to Firebase
- D-ID processes video to create avatar
- Avatar becomes available for use

### Step 4: Audio Extraction
- FFmpeg extracts audio from sample video
- Converts to WAV format
- Optimizes for voice cloning

### Step 5: Voice Cloning
- Audio uploaded to ElevenLabs
- Voice clone created
- Voice ID returned for future use

### Step 6: Script to Speech
- User enters text
- ElevenLabs generates speech with cloned voice
- MP3 file created locally

### Step 7: Final Video
- MP3 uploaded to Firebase
- D-ID creates talking video with avatar
- Final video URL returned

## 🚨 Troubleshooting

### Common Issues

1. **Firebase initialization failed**
   - Check credentials JSON path
   - Verify bucket name
   - Ensure Firebase project has Storage enabled

2. **FFmpeg not found**
   - Install FFmpeg and add to PATH
   - Restart terminal/command prompt

3. **Audio recording issues**
   - Check microphone permissions
   - Ensure microphone is working
   - Try different audio input device

4. **API errors**
   - Verify API keys are correct
   - Check account status and credits
   - Ensure internet connection

5. **Avatar creation fails**
   - Check video quality and duration
   - Ensure consent was properly verified
   - Try with shorter training video

### Error Messages

- `❌ Firebase initialization failed` - Check credentials and bucket name
- `❌ Audio extraction failed` - Install FFmpeg or check video file
- `❌ Voice cloning failed` - Check ElevenLabs API key and audio quality
- `❌ Avatar creation failed` - Check video requirements and consent process

## 📞 Support

For issues with:
- **D-ID API** - Contact D-ID support
- **ElevenLabs API** - Contact ElevenLabs support
- **Firebase** - Check Firebase documentation
- **Script functionality** - Check error messages and troubleshooting section

## 🔒 Security Notes

- Keep API keys secure and don't share them
- Firebase credentials contain sensitive information
- Generated videos and audio files are stored in Firebase
- Consider data retention policies for uploaded content

## 📝 License

This script is provided as-is for educational and development purposes. Please respect the terms of service for D-ID, ElevenLabs, and Firebase.
