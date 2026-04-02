"""States for group discovery and management."""

from aiogram.fsm.state import State, StatesGroup

class GroupsStates(StatesGroup):
    """FSM states for group-related flows."""
    waiting_for_search_keywords = State()
