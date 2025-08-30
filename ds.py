import discord
from discord.ext import commands
import yt_dlp
import asyncio
import os

# ───────────────────────────
# Настройки
intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix='!', intents=intents)

CACHE_DIR = "music_cache"
os.makedirs(CACHE_DIR, exist_ok=True)

# yt-dlp всегда конвертирует в opus
ytdl_opts = {
    'format': 'bestaudio/best',
    'outtmpl': f'{CACHE_DIR}/%(title)s.%(ext)s',
    'noplaylist': True,
    'quiet': True,
    'postprocessors': [{
        'key': 'FFmpegExtractAudio',
        'preferredcodec': 'opus',
        'preferredquality': '192',
    }],
}

ytdl = yt_dlp.YoutubeDL(ytdl_opts)
def format_time(seconds):
    minutes = seconds // 60
    sec = seconds % 60
    return f"{minutes}:{sec:02d}"
# ───────────────────────────
# Команда !play
@bot.command(name="play", aliases=["играть"])
async def play(ctx, *, query):
    if ctx.author.voice is None:
        await ctx.send(embed=discord.Embed(
            title="❌ Ошибка",
            description="Сначала подключись к голосовому каналу!",
            color=discord.Color.red()
        ))
        return

    channel = ctx.author.voice.channel
    voice_client = discord.utils.get(bot.voice_clients, guild=ctx.guild)
    if voice_client is None:
        voice_client = await channel.connect()
    else:
        await voice_client.move_to(channel)

    # Поиск 5 треков
    tracks = await asyncio.to_thread(
        lambda: ytdl.extract_info(f"ytsearch5:{query}", download=False)['entries']
    )
    if not tracks:
        await ctx.send(embed=discord.Embed(
            title="😢 Ничего не найдено",
            description="Попробуй другой запрос.",
            color=discord.Color.orange()
        ))
        return

    # Отправляем список треков
    embed = discord.Embed(
        title="🎶 Выбери трек (1-5)",
        color=discord.Color.blue()
    )
    for i, track in enumerate(tracks, 1):
        embed.add_field(
            name=f"{i}. {track['title']}",
            value=f"Автор: {track.get('uploader', 'неизвестен')}",
            inline=False
        )
    await ctx.send(embed=embed)

    def check(m):
        return m.author == ctx.author and m.content.isdigit() and 1 <= int(m.content) <= len(tracks)

    try:
        reply = await bot.wait_for('message', check=check, timeout=30)
        choice = int(reply.content) - 1
    except asyncio.TimeoutError:
        await ctx.send(embed=discord.Embed(
            title="⏳ Время вышло",
            description="Ты не выбрал трек.",
            color=discord.Color.red()
        ))
        return

    # Скачиваем выбранный трек
    track_info = tracks[choice]
    await asyncio.to_thread(lambda: ytdl.extract_info(track_info['webpage_url'], download=True))
    file_path = ytdl.prepare_filename(track_info)
    file_path = os.path.splitext(file_path)[0] + ".opus"  # гарантируем .opus

    # Чистим старые файлы кроме текущего
    for f in os.listdir(CACHE_DIR):
        if not f.endswith(".opus") or f not in file_path:
            try:
                os.remove(os.path.join(CACHE_DIR, f))
            except:
                pass

    # Воспроизведение
    if voice_client.is_playing():
        voice_client.stop()

    source = discord.FFmpegOpusAudio(file_path)
    voice_client.play(source)

    # Красивое embed-сообщение
    embed = discord.Embed(
        title="▶ Сейчас играет",
        description=f"**{track_info['title']}**",
        color=discord.Color.green()
    )
    embed.add_field(name="Длительность", value=f"{format_time(track_info.get('duration', 0))}", inline=True)
    embed.add_field(name="Канал", value=track_info.get('uploader', 'неизвестен'), inline=True)
    embed.set_thumbnail(url=track_info.get('thumbnail'))
    await ctx.send(embed=embed)

    # Обновляем статус бота
    bot.loop.create_task(update_status(voice_client, track_info['title'], track_info.get('duration', 0)))

# ───────────────────────────
# Обновление статуса

async def update_status(voice_client, title, duration):
    start_time = asyncio.get_event_loop().time()
    while voice_client.is_playing():
        elapsed = int(asyncio.get_event_loop().time() - start_time)
        await bot.change_presence(activity=discord.Activity(
            type=discord.ActivityType.listening,
            name=f"{title} | {format_time(elapsed)}/{format_time(duration)}"
        ))
        await asyncio.sleep(10)
    await bot.change_presence(activity=None)

# ───────────────────────────
# Команда !stop
@bot.command(name="stop", aliases=["стоп"])
async def stop(ctx):
    voice_client = discord.utils.get(bot.voice_clients, guild=ctx.guild)
    if voice_client and voice_client.is_playing():
        voice_client.stop()
        await voice_client.disconnect()
        await ctx.send(embed=discord.Embed(
            title="⏹ Музыка остановлена",
            color=discord.Color.red()
        ))
    else:
        await ctx.send(embed=discord.Embed(
            title="🤔 Ничего не играет",
            color=discord.Color.orange()
        ))

# ───────────────────────────
bot.run("TOKEN")
