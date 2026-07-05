import os
import time
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from dotenv import load_dotenv
from openai import OpenAI

# Carrega as configurações do arquivo .env
load_dotenv()

endpoint = ""
model_deployment = "sora-2"

# Obtém o provedor de token para autenticação do Azure OpenAI
token_provider = get_bearer_token_provider(
    DefaultAzureCredential(), "https://cognitiveservices.azure.com/.default"
)

# Inicializa o cliente OpenAI com o endpoint e o provedor de token
client = OpenAI(
    base_url=endpoint,
    api_key=token_provider,
)


def main():
    # Limpa o console
    os.system("cls" if os.name == "nt" else "clear")

    try:
        print("=== Video Generation Application ===\n")

        print("Step 1: Generating video from text prompt...")
        # Gera um vídeo a partir de um prompt de texto
        video = client.videos.create(
            model=model_deployment,
            prompt="A peaceful mountain lake at sunrise with mist rising from the water",
            size="1280x720",
            seconds="4",
        )
        video = poll_video_status(video.id)
        
        if video.status == "completed":
            download_video(video.id, "original_video.mp4")
            original_video_id = video.id

            # Passo 2: Faz o remix do vídeo com um estilo diferente
            print("\nStep 2: Remixing the video with a new color palette...")
            remixed = remix_video(
                original_video_id,
                "Shift the color palette to warm sunset tones with golden light",
            )

            if remixed.status == "completed":
                download_video(remixed.id, "remixed_video.mp4")

        print("\nStep 3: Generating a video from a reference image...")
        # Gera um vídeo a partir de uma imagem de referência
        video = generate_video_from_image(
            image_path="reference.png",
            prompt="The scene comes to life with gentle movement and ambient lighting",
            size="1280x720",
            seconds="4",
        )
        if video.status == "completed":
            download_video(video.id, "image_based_video.mp4")

        print("\n=== Video generation complete ===")

    except Exception as ex:
        print(f"An error occurred: {ex}")


def poll_video_status(video_id):
    """Consulta o status do vídeo a cada 20 segundos até terminar ou falhar."""
    video = client.videos.retrieve(video_id)

    while video.status not in ["completed", "failed", "cancelled"]:
        print(f"Status: {video.status}. Waiting 20 seconds...")
        time.sleep(20)
        video = client.videos.retrieve(video_id)

    if video.status == "completed":
        print("Video successfully completed!")
    else:
        print(f"Video creation ended with status: {video.status}")

    return video


def remix_video(video_id, prompt):
    """Cria um remix de um vídeo existente com um novo prompt."""
    print(f"Starting video remix for: {video_id}")

    video = client.videos.remix(
        video_id=video_id,
        prompt=prompt,
    )

    print(f"Remix started. New video ID: {video.id}")
    print(f"Initial status: {video.status}")

    video = poll_video_status(video.id)
    return video


def download_video(video_id, output_filename="output.mp4"):
    """Baixa o vídeo concluído para um arquivo local."""
    print(f"Downloading video {video_id}...")
    content = client.videos.download_content(video_id, variant="video")
    content.write_to_file(output_filename)
    print(f"Saved video to {output_filename}")


def generate_video_from_image(image_path, prompt, size="1280x720", seconds=8):
    """Gera um vídeo usando uma imagem de referência como o frame inicial."""
    print(f"Starting video generation from image: {image_path}")
    
    # Cria o vídeo com uma referência de imagem
    video = client.videos.create(
        model=model_deployment,
        prompt=prompt,
        size=size,
        seconds=seconds,
        input_reference=open(image_path, "rb"),
    )

    print(f"Video creation started. ID: {video.id}")
    print(f"Initial status: {video.status}")
    
    # Consulta o status até a conclusão
    video = poll_video_status(video.id)
    return video


if __name__ == '__main__': 
    main()