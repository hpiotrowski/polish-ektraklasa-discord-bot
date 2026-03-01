import discord
from discord.ext import commands
import requests
from dotenv import load_dotenv
import os
import datetime

load_dotenv()

intents = discord.Intents.default()
intents.message_content = True
bot=commands.Bot(command_prefix='!', intents=intents)

football_url='v3.football.api-sports.io'





def get_league_standings(league_id):
    url = f"https://{football_url}/standings?league={league_id}&season=2025"
    headers = {
        'x-apisports-key': os.getenv('api_token')
    }
    response = requests.get(url, headers=headers)
    if response.status_code == 200:
        data = response.json()
        return data['response'][0]['league']['standings'][0]
    else:
        print(f"Error fetching standings: {response.status_code}")
        return None

def get_today_matches():
    url = f"https://{football_url}/fixtures?league=106&season=2025&date={datetime.datetime.now().strftime('%Y-%m-%d')}"
    headers = {
        'x-apisports-key': os.getenv('api_token')
    }
    response = requests.get(url, headers=headers)
    if response.status_code == 200:
        data = response.json()
        return data['response']
    else:
        print(f"Error fetching today's matches: {response.status_code}")
        return None


@bot.command()
async def dzisiaj(ctx):
    matches = get_today_matches()
    if matches:
        message = "Dzisiejsze mecze:\n"
        for match in matches:
            home_team = match['teams']['home']['name']
            away_team = match['teams']['away']['name']
            match_time = match['fixture']['date']
            status = match['fixture']['status']['short']
            if status == 'NS':  # Not Started
                match_time = datetime.datetime.fromisoformat(match_time).strftime('%H:%M')
                message += f"{home_team} vs {away_team} - {match_time}\n"
            elif status == 'FT':  # Full Time
                home_score = match['goals']['home']
                away_score = match['goals']['away']
                message += f"{home_team} {home_score} - {away_score} {away_team} (FT)\n"
            else:
                message += f"{home_team} vs {away_team} - Status: {status}\n"
        await ctx.send(message)
    else:
        await ctx.send("Nie udało się pobrać dzisiejszych meczów.")


@bot.command()
async def tabela(ctx):
    league_id=106
    standings = get_league_standings(league_id)
    if standings:
        message = "Tabela ligowa:\n"
        for team in standings:
            message += f"{team['rank']}. {team['team']['name']} - {team['points']} pkt\n"
        await ctx.send(message)
    else:
        await ctx.send("Nie udało się pobrać tabeli ligowej.")


##live goal notifications
def get_match_events(match_id):
    url = f"https://{football_url}/fixtures/events?fixture={match_id}"
    headers = {
        'x-apisports-key': os.getenv('api_token')
    }
    response = requests.get(url, headers=headers)
    if response.status_code == 200:
        data = response.json()
        return data['response']
    else:
        print(f"Error fetching match events: {response.status_code}")
        return None




bot.run(os.getenv('discord_token'))