"""Collects every tool Jarvis can use. Add new skill functions here.

To grow Jarvis: write a documented, type-hinted function in a skills
module, then append it to this list. Gemini picks it up automatically.
"""
from jarvis.skills import comms_skills as comm
from jarvis.skills import file_skills as filek
from jarvis.skills import productivity_skills as prod
from jarvis.skills import research_skills as research
from jarvis.skills import system_skills as sysk
from jarvis.skills import web_skills as web


def get_tools() -> list:
    return [
        # ── System / hardware ──
        sysk.open_application, sysk.close_application,
        sysk.adjust_volume, sysk.media_control,
        sysk.set_brightness, sysk.open_folder,
        sysk.take_screenshot, sysk.start_screen_recording, sysk.stop_screen_recording,
        sysk.get_current_time, sysk.lock_computer,
        sysk.system_power, sysk.cancel_shutdown,
        # ── Web / browser / social / media ──
        sysk.open_website,
        web.open_youtube, web.open_reddit, web.open_social_media, web.play_spotify,
        # ── Live info & research (Google-Search grounded) ──
        research.research,
        # ── Files & folders ──
        filek.create_folder, filek.create_file, filek.rename_path,
        filek.move_path, filek.search_files, filek.delete_path,
        filek.save_text_to_file,
        # ── Productivity ──
        prod.set_timer, prod.set_alarm, prod.set_reminder,
        prod.add_task, prod.list_tasks, prod.remove_task, prod.read_clipboard,
        # ── Communication ──
        comm.send_whatsapp, comm.compose_email,
    ]
