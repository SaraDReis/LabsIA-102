import os

# import namespaces
from openai import OpenAI
from azure.identity import DefaultAzureCredential, get_bearer_token_provider


def main(): 
    # Clear the console
    os.system('cls' if os.name == 'nt' else 'clear')
    model_deployment = "gpt-4o"

    try:
        # Get configuration settings 
        
        
        # Initialize the OpenAI client
     
        openai_client = OpenAI(
            base_url="",
            api_key=""
            )
       


        # Loop until the user wants to quit
        while True:
            input_text = input('\nEnter a prompt (or type "quit" to exit): ')
            if input_text.lower() == "quit":
                break
            if len(input_text) == 0:
                print("Please enter a prompt.")
                continue

            # Get a response
            completion = openai_client.chat.completions.create(
                model=model_deployment,
                messages=[
                    {
                        "role": "system",
                        "content": "você é um especialista em rock com foco em doom metal."
                    },
                    {
                        "role": "user",
                        "content": input_text
                    }
                ]
            )
            print(completion.choices[0].message.content)

    except Exception as ex:
        print(ex)

if __name__ == '__main__': 
    main()