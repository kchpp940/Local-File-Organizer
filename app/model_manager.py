from output_filter import filter_specific_output
from nexa.gguf import NexaVLMInference, NexaTextInference


class ModelManager:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._image_inference = None
            cls._instance._text_inference = None
            cls._instance._initialized = False
        return cls._instance

    def ensure_initialized(self, silent=False):
        if not self._initialized:
            if not silent:
                print("Checking if the model is already downloaded. If not, downloading it now.")
            self._initialize_models()
            self._initialized = True

    def _initialize_models(self):
        model_path = "llava-v1.6-vicuna-7b:q4_0"
        model_path_text = "Llama3.2-3B-Instruct:q3_K_M"

        with filter_specific_output():
            self._image_inference = NexaVLMInference(
                model_path=model_path,
                local_path=None,
                stop_words=[],
                temperature=0.3,
                max_new_tokens=3000,
                top_k=3,
                top_p=0.2,
                profiling=False
            )

            self._text_inference = NexaTextInference(
                model_path=model_path_text,
                local_path=None,
                stop_words=[],
                temperature=0.5,
                max_new_tokens=3000,
                top_k=3,
                top_p=0.3,
                profiling=False
            )

        print("**----------------------------------------------**")
        print("**       Image inference model initialized      **")
        print("**       Text inference model initialized       **")
        print("**----------------------------------------------**")

    @property
    def image_inference(self):
        return self._image_inference

    @property
    def text_inference(self):
        return self._text_inference
