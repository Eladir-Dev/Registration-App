"""Seed content for the TriTerminal UI prototype."""

from copy import deepcopy

EVENTS = [
    {
        "id": "summit-2026",
        "name": "Regional Leadership Summit",
        "date": "November 24, 2026",
        "time": "9:00 AM – 4:30 PM",
        "location": "Harborview Conference Center",
        "description": "A full day of workshops, keynote sessions, and networking for emerging campus leaders.",
        "category": "Conference",
    },
    {
        "id": "innovation-lab",
        "name": "Innovation Lab: Community Solutions",
        "date": "November 25, 2026",
        "time": "10:00 AM – 12:30 PM",
        "location": "North Hall, Room 204",
        "description": "Collaborative design sessions focused on practical ideas for stronger communities.",
        "category": "Workshop",
    },
    {
        "id": "closing-social",
        "name": "Closing Reception",
        "date": "November 25, 2026",
        "time": "6:00 PM – 8:00 PM",
        "location": "Terrace Pavilion",
        "description": "An informal reception to celebrate the summit and connect with fellow participants.",
        "category": "Networking",
    },
]

ANNOUNCEMENTS = [
    {
        "id": "arrival",
        "title": "Arrival and check-in details",
        "date": "November 18, 2026",
        "summary": "Registration opens at 8:00 AM in the Harborview lobby. Please have your confirmation ready.",
        "body": "Registration opens at 8:00 AM in the Harborview Conference Center lobby. Your badge and welcome packet will be available at the check-in desk. If you have accommodation questions, visit the information desk beside registration.",
        "tag": "Important",
    },
    {
        "id": "shuttle",
        "title": "Updated shuttle schedule",
        "date": "November 16, 2026",
        "summary": "Shuttles between the hotel and conference venue will run every 20 minutes during peak hours.",
        "body": "Shuttles depart from the hotel entrance every 20 minutes between 7:30 and 9:30 AM, and from the venue every 20 minutes between 4:00 and 6:00 PM. Look for the blue TriTerminal sign at each stop.",
        "tag": "Travel",
    },
    {
        "id": "dietary",
        "title": "Meal preferences reminder",
        "date": "November 12, 2026",
        "summary": "Please update dietary requirements in your profile by November 20 so our team can plan ahead.",
        "body": "If you need to update meal preferences, contact the event team from your profile settings by November 20. The reception menu will include vegetarian and gluten-free options.",
        "tag": "Planning",
    },
]

INITIAL_ROOMS = [
    {"id": "A-214", "room": "A-214", "building": "Harborview Residence · North Wing", "capacity": 2, "available": False},
    {"id": "A-216", "room": "A-216", "building": "Harborview Residence · North Wing", "capacity": 2, "available": False},
    {"id": "B-108", "room": "B-108", "building": "Harborview Residence · South Wing", "capacity": 2, "available": False},
    {"id": "A-305", "room": "A-305", "building": "Harborview Residence · North Wing", "capacity": 2, "available": False},
    {"id": "B-112", "room": "B-112", "building": "Harborview Residence · South Wing", "capacity": 2, "available": True},
    {"id": "C-101", "room": "C-101", "building": "Harborview Residence · East Wing", "capacity": 2, "available": True},
]

INITIAL_ACTIVITIES = [
    {
        "id": "activity-1",
        "activity": "Opening keynote",
        "event": EVENTS[0]["name"],
        "scheduled": "November 24, 2026 · 9:00 AM",
        "location": "Harborview Conference Center · Main Hall",
        "description": "Welcome and opening remarks for summit participants.",
    },
    {
        "id": "activity-2",
        "activity": "Community solutions workshop",
        "event": EVENTS[1]["name"],
        "scheduled": "November 25, 2026 · 10:00 AM",
        "location": "North Hall · Room 204",
        "description": "Small-group design session and team presentations.",
    },
]

INITIAL_PARTICIPANTS = [
    {"id": 1, "name": "Alex Morgan", "email": "alex.morgan@example.com", "event": EVENTS[0]["name"], "room": "A-214"},
    {"id": 2, "name": "Jordan Lee", "email": "jordan.lee@example.com", "event": EVENTS[0]["name"], "room": "A-216"},
    {"id": 3, "name": "Sam Rivera", "email": "sam.rivera@example.com", "event": EVENTS[1]["name"], "room": "B-108"},
    {"id": 4, "name": "Taylor Kim", "email": "taylor.kim@example.com", "event": EVENTS[2]["name"], "room": "A-305"},
    {"id": 5, "name": "Casey Patel", "email": "casey.patel@example.com", "event": EVENTS[0]["name"], "room": "B-112"},
]


def initial_participants():
    """Return a fresh mutable copy for this app session."""
    return deepcopy(INITIAL_PARTICIPANTS)
