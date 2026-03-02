import asyncio
import discord
from discord.ext import commands,tasks
import requests
from dotenv import load_dotenv
import os
import datetime

load_dotenv()

intents = discord.Intents.default()
intents.message_content = True
bot=commands.Bot(command_prefix='!', intents=intents)
GUILD_ID=int(os.getenv('GUILD_ID'))

football_url='v3.football.api-sports.io'




print(discord.__version__)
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

async def create_match_channel(guild,fixture_name):
    category = discord.utils.get(guild.categories, name="Live Matches")
    if not category:
        category = await guild.create_category("Live Matches")
    channel=await guild.create_text_channel(fixture_name, category=category)
    return channel.id
    

today_channels={}
@tasks.loop(hours=24)
async def daily_prep():
    fixtures = get_today_matches()
    guild=bot.get_guild(GUILD_ID)

    for m_id in today_channels.keys():
        channel=bot.get_channel(today_channels[m_id])
        if channel:
            try:
                await channel.delete()
            except Exception as e:
                print(f"Error deleting channel {channel.name}: {e}")
    today_channels.clear()
    already_reported_goals.clear()



    if fixtures:
        for fixture in fixtures:
            m_id=fixture['fixture']['id']
            name=f"{fixture['teams']['home']['name']} vs {fixture['teams']['away']['name']}"
            channel_id=await create_match_channel(guild,name)
            today_channels[m_id]=channel_id
    else:
        print("Nie udało się pobrać dzisiejszych meczów.")
            

already_reported_goals=set()
@tasks.loop(minutes=1)
async def check_live_matches():
    for match_id, channel_id in today_channels.items():
        events = get_match_events(match_id)
         
        if events:
            for event in events:
                if event['time']['elapsed'] not in already_reported_goals:
                    if event['type'] == 'Goal':
                        team = event['team']['name']
                        scorer = event['player']['name']
                        time_elapsed = event['time']['elapsed']
                        message = f"⚽︎GOAL! {team} - {scorer} ({time_elapsed}')"
                        channel = bot.get_channel(channel_id)
                        await channel.send(message)
                        already_reported_goals.add(time_elapsed)
                    if event['type'] == 'Card':
                        team = event['team']['name']
                        player = event['player']['name']
                        time_elapsed = event['time']['elapsed']
                        if event['detail']=='Red Card':
                            message = f"🟥 RED CARD! {team} - {player} ({time_elapsed}')"
                        elif event['detail']=='Yellow Card':
                            message = f"🟨 YELLOW CARD! {team} - {player} ({time_elapsed}')"
                        channel = bot.get_channel(channel_id)
                        await channel.send(message)
                        already_reported_goals.add(time_elapsed)
                    if event['type'] == 'Substitution':
                        team = event['team']['name']
                        player_out = event['assist']['name'] if event['assist'] else 'Unknown'
                        player_in = event['player']['name']
                        time_elapsed = event['time']['elapsed']
                        message = f"🔄 SUBSTITUTION! {team} - {player_out} OUT, {player_in} IN ({time_elapsed}')"
                        channel = bot.get_channel(channel_id)
                        await channel.send(message)
                        already_reported_goals.add(time_elapsed)
                else:
                    continue
        else:   
            print(f"Nie udało się pobrać wydarzeń dla meczu {match_id}.")






@bot.event
async def on_ready():
    print(f'Logged as{bot.user}')
    if not daily_prep.is_running():
        daily_prep.start()
    if not check_live_matches.is_running():
        check_live_matches.start()
bot.run(os.getenv('discord_token'))