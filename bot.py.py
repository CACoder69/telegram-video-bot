import os
import sys
import logging
import subprocess
from pathlib import Path
from datetime import datetime
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
import asyncio
import ssl
import certifi

# ============================================
# SIMPLE CONFIGURATION
# ============================================

# Your bot token
BOT_TOKEN = "8505459365:AAEVtCCA5xVevwkaCgddQuzei7CIqV4HIII"

# Setup logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Create downloads folder
DOWNLOAD_DIR = "downloads"
Path(DOWNLOAD_DIR).mkdir(exist_ok=True)

# Find yt-dlp.exe
YTDLP_PATH = os.path.join(os.path.dirname(__file__), 'yt-dlp.exe')
if not os.path.exists(YTDLP_PATH):
    YTDLP_PATH = 'yt-dlp.exe'  # Try system PATH

# ============================================
# FIX SSL CERTIFICATE ISSUES
# ============================================

# Use certifi for proper SSL certificates
os.environ['SSL_CERT_FILE'] = certifi.where()
os.environ['REQUESTS_CA_BUNDLE'] = certifi.where()

# ============================================
# SIMPLE DOWNLOAD FUNCTION
# ============================================

async def download_video_simple(url, update, context):
    """Simplest possible download function"""
    
    status_msg = await update.message.reply_text("⏳ Starting download...")
    
    if not os.path.exists(YTDLP_PATH):
        await status_msg.edit_text(
            "❌ yt-dlp.exe not found!\n"
            "Download from: https://github.com/yt-dlp/yt-dlp/releases"
        )
        return None
    
    # Simple filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = os.path.join(DOWNLOAD_DIR, f"video_{timestamp}.mp4")
    
    # Simple command - no complex options
    cmd = [
        YTDLP_PATH,
        '-f', 'best[ext=mp4]/best',  # Best MP4 or best quality
        '-o', output_file,
        '--no-warnings',
        '--no-playlist',  # Don't download playlists
        url
    ]
    
    try:
        await status_msg.edit_text("📥 Downloading... (this may take a few minutes)")
        
        # Run the command
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        
        stdout, stderr = await process.communicate()
        
        if process.returncode == 0 and os.path.exists(output_file):
            file_size = os.path.getsize(output_file) / (1024 * 1024)
            await status_msg.edit_text(f"✅ Download complete! ({file_size:.1f}MB)\nNow uploading...")
            return output_file
        else:
            error_msg = stderr.decode() if stderr else "Unknown error"
            logger.error(f"Download failed: {error_msg}")
            await status_msg.edit_text(f"❌ Download failed. Check console for details.")
            return None
            
    except Exception as e:
        logger.error(f"Download error: {e}")
        await status_msg.edit_text(f"❌ Error: {str(e)[:100]}")
        return None

# ============================================
# UPLOAD FUNCTION WITH LARGE TIMEOUTS
# ============================================

async def upload_video_simple(video_path, update, context, status_msg):
    """Upload with large timeouts for big files"""
    
    file_size = os.path.getsize(video_path) / (1024 * 1024)
    file_size_gb = file_size / 1024
    
    size_warning = f" ({file_size_gb:.2f}GB)" if file_size_gb > 1 else f" ({file_size:.1f}MB)"
    
    try:
        await status_msg.edit_text(
            f"📤 Uploading {size_warning} file to Telegram...\n"
            f"This may take several minutes for large files."
        )
        
        # Use extremely high timeouts for large files
        with open(video_path, 'rb') as f:
            await update.message.reply_document(
                document=f,
                filename=os.path.basename(video_path),
                caption=f"🎬 Video {size_warning}",
                read_timeout=600,      # 10 minutes
                write_timeout=600,      # 10 minutes
                connect_timeout=120,    # 2 minutes
                pool_timeout=120        # 2 minutes
            )
        
        await status_msg.edit_text("✅ Upload complete! Video sent successfully.")
        return True
        
    except Exception as e:
        logger.error(f"Upload error: {e}")
        
        # Give helpful message based on error
        if "Timed out" in str(e):
            await status_msg.edit_text(
                f"❌ Upload timed out. The file is too large for Telegram's servers.\n"
                f"File saved locally at: {video_path}\n"
                f"You can find it in the '{DOWNLOAD_DIR}' folder."
            )
        else:
            await status_msg.edit_text(
                f"❌ Upload failed: {str(e)[:100]}\n"
                f"File saved locally at: {video_path}"
            )
        return False

# ============================================
# BOT COMMANDS
# ============================================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start command"""
    await update.message.reply_text(
        "🎬 **Video Downloader Bot**\n\n"
        "Simply send me any video link and I'll download it!\n\n"
        "✅ Works with YouTube, Vimeo, and many sites\n"
        "✅ Files up to 2GB supported\n"
        "✅ Just paste the link and wait\n\n"
        "⚠️ Large files (>500MB) may take 5-10 minutes to upload",
        parse_mode='Markdown'
    )

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Help command"""
    await update.message.reply_text(
        "📖 **How to use:**\n\n"
        "1. Copy any video link\n"
        "2. Paste it here\n"
        "3. Wait for download and upload\n\n"
        "⏱️ **Estimated times:**\n"
        "• Small videos (<100MB): 1-2 minutes\n"
        "• Medium videos (100-500MB): 3-5 minutes\n"
        "• Large videos (>500MB): 5-15 minutes\n\n"
        "📁 If upload fails, the file is saved locally in the 'downloads' folder",
        parse_mode='Markdown'
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle video links"""
    
    # Check if it's a link
    text = update.message.text.strip()
    if not (text.startswith('http://') or text.startswith('https://')):
        await update.message.reply_text("❌ Please send a valid link")
        return
    
    logger.info(f"Processing: {text}")
    
    # Acknowledge
    status_msg = await update.message.reply_text("✅ Link received! Processing...")
    
    # Download
    video_path = await download_video_simple(text, update, context)
    
    # Upload if successful
    if video_path and os.path.exists(video_path):
        success = await upload_video_simple(video_path, update, context, status_msg)
        
        # Clean up only if upload was successful
        if success:
            try:
                os.remove(video_path)
                logger.info(f"Cleaned up: {video_path}")
            except:
                pass
        else:
            # Keep file if upload failed
            await status_msg.edit_text(
                f"{status_msg.text}\n\n"
                f"📁 File saved at: {video_path}"
            )

# ============================================
# MAIN FUNCTION
# ============================================

def main():
    """Start the bot"""
    
    logger.info("=" * 50)
    logger.info("STARTING VIDEO DOWNLOADER BOT")
    logger.info("=" * 50)
    
    # Check yt-dlp
    if os.path.exists(YTDLP_PATH):
        logger.info(f"✅ yt-dlp.exe found")
    else:
        logger.error("❌ yt-dlp.exe not found in bot folder!")
        logger.error(f"Please download it from:")
        logger.error("https://github.com/yt-dlp/yt-dlp/releases")
        logger.error(f"And place it in: {os.path.dirname(__file__)}")
        input("Press Enter to exit...")
        return
    
    # Create application with increased timeouts
    try:
        application = (
            Application.builder()
            .token(BOT_TOKEN)
            .connect_timeout(60)
            .read_timeout(60)
            .write_timeout(60)
            .pool_timeout(60)
            .build()
        )
        logger.info("✅ Bot application created")
    except Exception as e:
        logger.error(f"❌ Failed to create bot: {e}")
        input("Press Enter to exit...")
        return
    
    # Add handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    # Start bot
    logger.info("=" * 50)
    logger.info("🤖 BOT IS RUNNING!")
    logger.info("📱 Send /start on Telegram")
    logger.info("=" * 50)
    
    # Run with simple polling
    try:
        application.run_polling(drop_pending_updates=True)
    except Exception as e:
        logger.error(f"❌ Bot error: {e}")
        input("Press Enter to exit...")

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        logger.info("👋 Bot stopped by user")
    except Exception as e:
        logger.error(f"💥 Unexpected error: {e}")
        input("Press Enter to exit...")