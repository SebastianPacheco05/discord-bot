import discord
from discord.ext import commands
import os
from datetime import datetime, timedelta
from dotenv import load_dotenv
import json

load_dotenv()

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="--", intents=intents)

cooldowns = {}
FAC_JSON = "facciones.json"

def cargar_facciones():
    if not os.path.exists(FAC_JSON):
        return []
    with open(FAC_JSON, "r", encoding="utf-8") as f:
        return json.load(f)

def guardar_facciones(data):
    with open(FAC_JSON, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def obtener_faccion(usuario):
    facciones = cargar_facciones()
    nombres = [f["nombre"] for f in facciones]
    for rol in usuario.roles:
        if rol.name in nombres:
            return rol
    return None

async def obtener_categoria_faccion(guild):
    categoria = discord.utils.get(guild.categories, name="FACCION")
    if not categoria:
        categoria = await guild.create_category("FACCION")
    return categoria

@bot.event
async def on_ready():
    print(f"Bot conectado como {bot.user}")

@bot.command()
@commands.has_permissions(administrator=True)
async def crear(ctx, nombre: str):
    facciones = cargar_facciones()

    if any(f["nombre"].lower() == nombre.lower() for f in facciones):
        await ctx.send("Esa facción ya existe")
        return

    guild = ctx.guild
    categoria = await obtener_categoria_faccion(guild)

    rol_faccion = await guild.create_role(name=nombre)
    rol_lider = await guild.create_role(name=f"Lider de {nombre}")

    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        rol_faccion: discord.PermissionOverwrite(view_channel=True, send_messages=True),
        rol_lider: discord.PermissionOverwrite(view_channel=True, send_messages=True),
        guild.me: discord.PermissionOverwrite(view_channel=True)
    }

    canal = await guild.create_text_channel(
        name=nombre,
        category=categoria,
        overwrites=overwrites
    )

    await ctx.author.add_roles(rol_faccion, rol_lider)

    facciones.append({
        "lider": str(ctx.author),
        "nombre": nombre
    })

    guardar_facciones(facciones)

    await canal.send(f"🏰 Facción **{nombre}** creada\n👑 Líder: {ctx.author.mention}")
    await ctx.send(f"Facción **{nombre}** creada correctamente")

@bot.command()
async def unirme(ctx, nombre: str):
    facciones = cargar_facciones()

    if not any(f["nombre"].lower() == nombre.lower() for f in facciones):
        await ctx.send("La facción no existe")
        return

    if obtener_faccion(ctx.author):
        await ctx.send("Ya perteneces a una facción")
        return

    rol = discord.utils.get(ctx.guild.roles, name=nombre)

    clave = (ctx.author.id, nombre)
    if clave in cooldowns and cooldowns[clave] > datetime.now():
        await ctx.send("No puedes volver a esta facción todavía")
        return

    await ctx.author.add_roles(rol)
    await ctx.send(f"Te uniste a **{nombre}**")

@bot.command()
async def salir(ctx):
    facciones = cargar_facciones()
    rol_faccion = obtener_faccion(ctx.author)

    if not rol_faccion:
        await ctx.send("No estás en ninguna facción")
        return

    nombre = rol_faccion.name
    rol_lider = discord.utils.get(ctx.guild.roles, name=f"Lider de {nombre}")
    es_lider = rol_lider in ctx.author.roles

    if es_lider:
        canal = discord.utils.get(ctx.guild.text_channels, name=nombre)
        if canal:
            await canal.delete()

        if rol_lider:
            await rol_lider.delete()

        if rol_faccion:
            await rol_faccion.delete()

        facciones = [f for f in facciones if f["nombre"] != nombre]
        guardar_facciones(facciones)

        await ctx.send(f"🗑️ La facción **{nombre}** fue eliminada porque el líder salió")
        return

    await ctx.author.remove_roles(rol_faccion)
    await ctx.send(f"Saliste de la facción **{nombre}**")

@bot.command()
async def kick(ctx, usuario: discord.Member):
    faccion = obtener_faccion(ctx.author)
    if not faccion:
        await ctx.send("No perteneces a ninguna facción")
        return

    rol_lider = discord.utils.get(ctx.guild.roles, name=f"Lider de {faccion.name}")
    if rol_lider not in ctx.author.roles:
        await ctx.send("Solo el líder puede expulsar miembros")
        return

    if faccion not in usuario.roles:
        await ctx.send("Ese usuario no pertenece a tu facción")
        return

    roles_remover = [r for r in usuario.roles if r.name in [faccion.name, f"Lider de {faccion.name}"]]
    await usuario.remove_roles(*roles_remover)

    cooldowns[(usuario.id, faccion.name)] = datetime.now() + timedelta(days=3)

    await ctx.send(f"{usuario.mention} fue expulsado de **{faccion.name}**")

@bot.command()
async def facciones(ctx):
    facciones = cargar_facciones()
    if not facciones:
        await ctx.send("No hay facciones creadas")
        return

    lista = "\n".join(f"- {f['nombre']} (Líder: {f['lider']})" for f in facciones)
    await ctx.send(f"📜 **Facciones actuales:**\n{lista}")
    
@bot.command()
async def liderazgo(ctx, usuario: discord.Member):
    rol_faccion = obtener_faccion(ctx.author)
    if not rol_faccion:
        await ctx.send("No perteneces a ninguna facción")
        return

    rol_lider = discord.utils.get(ctx.guild.roles, name=f"Lider de {rol_faccion.name}")

    if rol_lider not in ctx.author.roles:
        await ctx.send("Solo el líder puede transferir el liderazgo")
        return

    if rol_faccion not in usuario.roles:
        await ctx.send("Ese usuario no pertenece a tu facción")
        return

    await ctx.author.remove_roles(rol_lider)
    await usuario.add_roles(rol_lider)

    facciones = cargar_facciones()
    for f in facciones:
        if f["nombre"] == rol_faccion.name:
            f["lider"] = str(usuario)
            break

    guardar_facciones(facciones)

    await ctx.send(f"👑 El liderazgo de **{rol_faccion.name}** fue transferido a {usuario.mention}")

@bot.command()
async def ayuda(ctx):
    await ctx.send(
        "**Comandos disponibles:**\n"
        "`--crear <nombre>` Crear una facción\n"
        "`--unirme <nombre>` Unirse a una facción\n"
        "`--salir` Salir de tu facción\n"
        "`--kick <@usuario>` Expulsar miembro (solo líder)\n"
        "`--facciones` Ver facciones\n"
        "`--ayuda` Ver comandos\n"
        "`--liderazgo <@usuario>` Transferir el liderazgo a otro miembro"
    )

bot.run(os.getenv("TOKEN"))
