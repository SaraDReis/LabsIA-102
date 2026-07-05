import os
import asyncio
import base64
import queue
from dotenv import load_dotenv
import pyaudio

from azure.identity.aio import AzureCliCredential
from azure.ai.voicelive.aio import connect
from azure.ai.voicelive.models import (
    InputAudioFormat,
    Modality,
    OutputAudioFormat,
    RequestSession,
    ServerEventType,
    AudioNoiseReduction,
    AudioEchoCancellation,
    AzureSemanticVadMultilingual
) 

def main():
    try:
        os.system('cls' if os.name == 'nt' else 'clear')
        load_dotenv()
        endpoint = "" 
        
        credential = AzureCliCredential()
        
        assistant = VoiceAssistant(
            endpoint=endpoint,
            credential=credential,
        )
        
        try:
            asyncio.run(assistant.start())
        except KeyboardInterrupt:
            print("\n👋 Goodbye!")

    except Exception as e:
        print(f"❌ An error occurred: {e}")


class VoiceAssistant:
    
    def __init__(self, endpoint, credential):
        self.endpoint = endpoint
        self.credential = credential
    
    async def start(self):
        print("\n" + "=" * 60)
        print("🎙️  AZURE VOICELIVE VOICE AGENT")
        print("=" * 60)
        
        try:
            # ALTERAÇÃO: adicionado model="gpt-realtime" direto no connect()
            # O RequestSession e agent_config ignoravam o parâmetro
            # O serviço exige o modelo na chamada de conexão
            async with connect(
                endpoint=self.endpoint,
                credential=self.credential,
                api_version="2026-01-01-preview",
                model="gpt-realtime",  # <-- NOVO: substitua pelo nome exato do deployment
            ) as connection:
                self.connection = connection
                self.audio_processor = AudioProcessor(connection)
                await self.setup_session()
                self.audio_processor.start_playback()
                print("\n✅ Ready! Start speaking...")
                print("Press Ctrl+C to exit\n")
                await self.process_events()
        
        finally:
            if hasattr(self, 'audio_processor'):
                self.audio_processor.shutdown()
    
    async def setup_session(self):
        session_config = RequestSession(
            modalities=[Modality.TEXT, Modality.AUDIO],
            input_audio_format=InputAudioFormat.PCM16,
            output_audio_format=OutputAudioFormat.PCM16,
            turn_detection=AzureSemanticVadMultilingual(),
            input_audio_echo_cancellation=AudioEchoCancellation(),
            input_audio_noise_reduction=AudioNoiseReduction(type="azure_deep_noise_suppression")
        )
        await self.connection.session.update(session=session_config)
        print("⚙️  Session configured")
    
    async def process_events(self):
        async for event in self.connection:
            await self.handle_event(event)
    
    async def handle_event(self, event):
        if event.type == ServerEventType.SESSION_UPDATED:
            print(f"📡 Connected!")
            self.audio_processor.start_capture()
        elif event.type == ServerEventType.CONVERSATION_ITEM_INPUT_AUDIO_TRANSCRIPTION_COMPLETED:
            print(f'👤 You: {event.get("transcript", "")}')
        elif event.type == ServerEventType.RESPONSE_AUDIO_TRANSCRIPT_DONE:
            print(f'🤖 Agent: {event.get("transcript", "")}')
        elif event.type == ServerEventType.INPUT_AUDIO_BUFFER_SPEECH_STARTED:
            self.audio_processor.clear_playback_queue()
            print("🎤 Listening...")
        elif event.type == ServerEventType.INPUT_AUDIO_BUFFER_SPEECH_STOPPED:
            print("🤔 Thinking...")
        elif event.type == ServerEventType.RESPONSE_AUDIO_DELTA:
            self.audio_processor.queue_audio(event.delta)
        elif event.type == ServerEventType.RESPONSE_AUDIO_DONE:
            print("✓ Response complete\n")
        elif event.type == ServerEventType.ERROR:
            print("\n" + "="*50)
            print("🔍 DIAGNÓSTICO DO ERRO:")
            print(f"   Objeto completo : {event}")
            try:
                print(f"   error.message  : {event.error.message}")
                print(f"   error.code     : {event.error.code}")
                print(f"   error.type     : {event.error.type}")
                print(f"   error.param    : {event.error.param}")
            except:
                pass
            print("="*50 + "\n")


class AudioProcessor:
    
    def __init__(self, connection):
        self.connection = connection
        self.audio = pyaudio.PyAudio()
        self.format = pyaudio.paInt16
        self.channels = 1
        self.rate = 24000
        self.chunk_size = 1200
        self.input_stream = None
        self.output_stream = None
        self.playback_queue = queue.Queue()
    
    def start_capture(self):
        def capture_callback(in_data, frame_count, time_info, status):
            audio_base64 = base64.b64encode(in_data).decode("utf-8")
            asyncio.run_coroutine_threadsafe(
                self.connection.input_audio_buffer.append(audio=audio_base64),
                self.loop
            )
            return (None, pyaudio.paContinue)
        
        self.loop = asyncio.get_event_loop()
        self.input_stream = self.audio.open(
            format=self.format, channels=self.channels, rate=self.rate,
            input=True, frames_per_buffer=self.chunk_size,
            stream_callback=capture_callback
        )
        print("🎤 Microphone started")
    
    def start_playback(self):
        remaining = bytes()
        
        def playback_callback(in_data, frame_count, time_info, status):
            nonlocal remaining
            bytes_needed = frame_count * pyaudio.get_sample_size(pyaudio.paInt16)
            output = remaining[:bytes_needed]
            remaining = remaining[bytes_needed:]
            while len(output) < bytes_needed:
                try:
                    audio_data = self.playback_queue.get_nowait()
                    if audio_data is None:
                        break
                    output += audio_data
                except queue.Empty:
                    output += bytes(bytes_needed - len(output))
                    break
            if len(output) > bytes_needed:
                remaining = output[bytes_needed:]
                output = output[:bytes_needed]
            return (output, pyaudio.paContinue)
        
        self.output_stream = self.audio.open(
            format=self.format, channels=self.channels, rate=self.rate,
            output=True, frames_per_buffer=self.chunk_size,
            stream_callback=playback_callback
        )
        print("🔊 Speakers ready")
    
    def queue_audio(self, audio_data):
        self.playback_queue.put(audio_data)
    
    def clear_playback_queue(self):
        while not self.playback_queue.empty():
            try:
                self.playback_queue.get_nowait()
            except queue.Empty:
                break
    
    def shutdown(self):
        if self.input_stream:
            self.input_stream.stop_stream()
            self.input_stream.close()
        if self.output_stream:
            self.playback_queue.put(None)
            self.output_stream.stop_stream()
            self.output_stream.close()
        self.audio.terminate()
        print("🔇 Audio stopped")


if __name__ == "__main__":
    main()