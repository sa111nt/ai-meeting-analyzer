import logging

from faster_whisper import WhisperModel

from app.config import settings

logger = logging.getLogger(__name__)


class AudioTranscriber:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(AudioTranscriber, cls).__new__(cls)
            cls._instance._initialize()
        return cls._instance

    def _initialize(self):
        logger.info(
            f"Loading Whisper model '{settings.whisper_model_size}' into memory..."
        )
        self.model = WhisperModel(
            settings.whisper_model_size,
            device=settings.whisper_device,
            compute_type=settings.whisper_compute_type,
        )
        logger.info("Whisper model loaded successfully.")

    def transcribe(self, file_path: str) -> str:
        logger.info(f"Transcribing {file_path}...")
        segments, info = self.model.transcribe(file_path, beam_size=5)

        text = " ".join([segment.text for segment in segments])
        return text.strip()


transcriber = AudioTranscriber()
