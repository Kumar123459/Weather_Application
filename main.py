
import os
import json
import requests
import streamlit as st
from dotenv import load_dotenv
from groq import Groq, GroqError

# --------------------------------
# Streamlit configuration
# --------------------------------

st.set_page_config(
    page_title="AI Weather Assistant",
    page_icon="🌤️",
    layout="centered"
)

load_dotenv()

groq_api_key = os.getenv("GROQ_API_KEY")
weather_api_key = os.getenv("WEATHER_API_KEY")

st.title("🌤️ AI Weather Assistant")
st.write("Get real-time weather information using AI.")

# --------------------------------
# API key validation
# --------------------------------

if not groq_api_key or not weather_api_key:
    st.error(
        "API keys are missing. Please configure "
        "GROQ_API_KEY and WEATHER_API_KEY in Render Environment."
    )
    st.stop()

client = Groq(api_key=groq_api_key)

# --------------------------------
# Weather function
# --------------------------------

def get_weather(location):

    url = "https://api.openweathermap.org/data/2.5/weather"

    try:
        response = requests.get(
            url,
            params={
                "q": location,
                "units": "metric",
                "appid": weather_api_key
            },
            timeout=15
        )

        response.raise_for_status()
        data = response.json()

    except requests.exceptions.RequestException as exc:
        return {"error": f"Unable to fetch weather data: {exc}"}

    if data.get("cod") == 200:
        return {
            "location": data["name"],
            "country": data["sys"]["country"],
            "temperature": data["main"]["temp"],
            "feels_like": data["main"]["feels_like"],
            "humidity": data["main"]["humidity"],
            "description": data["weather"][0]["description"],
            "wind_speed": data["wind"]["speed"]
        }

    return {"error": data.get("message", "Weather not available.")}


# --------------------------------
# Groq function calling definition
# --------------------------------

tools = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Get current weather information for a city.",
            "parameters": {
                "type": "object",
                "properties": {
                    "location": {
                        "type": "string",
                        "description": "City name, for example Hyderabad or London."
                    }
                },
                "required": ["location"]
            }
        }
    }
]


# --------------------------------
# AI weather assistant
# --------------------------------

def ask_weather_assistant(location):

    messages = [
        {
            "role": "system",
            "content": (
                "You are a helpful AI weather assistant. "
                "Use the get_weather function to retrieve current weather. "
                "Explain the returned weather information clearly. "
                "Never invent weather information."
            )
        },
        {
            "role": "user",
            "content": f"Tell me the current weather in {location}."
        }
    ]

    try:

        response = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=messages,
            tools=tools,
            tool_choice="auto"
        )

        assistant_message = response.choices[0].message

        weather_data = None

        if assistant_message.tool_calls:

            messages.append(
                assistant_message.model_dump(exclude_none=True)
            )

            for tool_call in assistant_message.tool_calls:

                if tool_call.function.name == "get_weather":

                    arguments = json.loads(
                        tool_call.function.arguments
                    )

                    city = arguments.get("location", "").strip()

                    if not city:
                        return None, "Please enter a valid city name."

                    weather_data = get_weather(city)

                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps(weather_data)
                    })

        else:
            # Fallback if the AI does not call the weather function.
            weather_data = get_weather(location)

            messages.append({
                "role": "assistant",
                "content": assistant_message.content or
                           "I will retrieve the weather information."
            })

            messages.append({
                "role": "user",
                "content": (
                    "Here is the current weather data: "
                    + json.dumps(weather_data)
                    + ". Explain it clearly without inventing details."
                )
            })

        if weather_data and "error" in weather_data:
            return weather_data, weather_data["error"]

        final_response = client.chat.completions.create(
            model="openai/gpt-oss-120b",
            messages=messages
        )

        answer = final_response.choices[0].message.content

        return weather_data, answer or "Weather information retrieved."

    except (GroqError, ValueError, KeyError, TypeError) as exc:
        return None, f"AI assistant error: {exc}"


# --------------------------------
# Streamlit user interface
# --------------------------------

with st.form("weather_form"):

    location = st.text_input(
        "Enter city name",
        placeholder="Example: Hyderabad, London, Mumbai"
    )

    submitted = st.form_submit_button(
        "🔍 Get Weather",
        use_container_width=True
    )

if submitted:

    if not location.strip():

        st.warning("Please enter a city name.")

    else:

        with st.spinner("Fetching weather information..."):

            weather_data, answer = ask_weather_assistant(
                location.strip()
            )

        if weather_data and "error" not in weather_data:

            st.success("Weather information retrieved successfully!")

            st.subheader(
                f"🌍 {weather_data['location']}, "
                f"{weather_data['country']}"
            )

            col1, col2 = st.columns(2)

            with col1:
                st.metric(
                    "Temperature",
                    f"{weather_data['temperature']} °C"
                )

            with col2:
                st.metric(
                    "Feels Like",
                    f"{weather_data['feels_like']} °C"
                )

            st.write(
                f"**Condition:** {weather_data['description'].title()}"
            )

            st.write(
                f"**Humidity:** {weather_data['humidity']}%"
            )

            st.write(
                f"**Wind Speed:** {weather_data['wind_speed']} m/s"
            )

            st.divider()

            st.subheader("🤖 AI Weather Analysis")
            st.write(answer)

        else:

            st.error(answer)
