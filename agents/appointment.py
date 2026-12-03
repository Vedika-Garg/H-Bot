
"""Stateful appointment agent for HBot."""

import json
import os
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from langchain_core.messages import HumanMessage, SystemMessage

from agents.llm import llm
from agents.tools import call

TZ = ZoneInfo(os.getenv("APP_TZ", "Asia/Kolkata"))

FIELDS = (
    "action", "doctor_name", "department", "doctor_id",
    "date", "time", "slot_id", "patient_id", "phone",
    "name", "age", "appointment_id", "new_slot_id",
    "reason", "not_registered"
)


def extract(message, draft):
    today = datetime.now(TZ).date()

    prompt = f"""
You are HBot's appointment information extractor.

Today: {today.isoformat()} ({today:%A}).
Timezone: {TZ}.

Current conversation context:
{json.dumps(draft, default=str)}

Return ONLY a JSON object containing:
{", ".join(FIELDS)}

Actions:
doctors, slots, book, register, view, update, cancel, help.

Rules:
- Extract values from the CURRENT message only.
- Missing values must be null.
- Never invent IDs, names, phone numbers or slots.
- Brain doctor means Neurology.
- Heart doctor means Cardiology.
- "I am not registered" means not_registered=true.
- "Book it" means action=book.
- "Show appointments" means action=view.
- Resolve weekdays to the next occurrence.
- "Next Monday" means Monday of the following week.
- Dates must be YYYY-MM-DD.
- Times must be HH:MM in 24-hour format.
- Do not copy values from the context.
"""

    response = llm().invoke([
        SystemMessage(content=prompt),
        HumanMessage(content=message)
    ])

    raw = str(response.content).strip()
    raw = re.sub(
        r"^```(?:json)?\s*|\s*```$",
        "",
        raw,
        flags=re.I
    ).strip()

    try:
        result = json.loads(raw)
        if isinstance(result, dict):
            return {key: result.get(key) for key in FIELDS}
    except (ValueError, TypeError):
        pass

    return {}


def positive(value, label):
    try:
        number = int(value)
        if number > 0:
            return number
    except (ValueError, TypeError):
        pass

    raise ValueError(f"{label} must be a positive integer.")


def verify(draft):
    return call(
        "POST",
        "/patients/verify",
        json={
            "patient_id": positive(
                draft["patient_id"], "Patient ID"
            ),
            "phone": str(draft["phone"]).strip()
        }
    )


def doctors(draft):
    if draft.get("doctor_id"):
        doctor_id = positive(
            draft["doctor_id"], "Doctor ID"
        )
        return [call("GET", f"/doctors/{doctor_id}")]

    params = {}

    if draft.get("doctor_name"):
        params["name"] = draft["doctor_name"]

    if draft.get("department"):
        params["department"] = draft["department"]

    if params:
        return call(
            "GET", "/doctors/search", params=params
        ) or []

    return call("GET", "/doctors/") or []


def slot_list(doctor_id, day):
    return call(
        "GET",
        "/slots/available",
        params={
            "doctor_id": positive(
                doctor_id, "Doctor ID"
            ),
            "slot_date": day
        }
    ) or []


def date_value(value):
    if not value:
        return None

    day = datetime.strptime(
        str(value), "%Y-%m-%d"
    ).date()

    if day < datetime.now(TZ).date():
        raise ValueError("Please choose a future date.")

    return day.isoformat()


def time_value(value):
    if not value:
        return None

    return datetime.strptime(
        str(value), "%H:%M"
    ).strftime("%H:%M")


def format_slots(slots, limit=10):
    if not slots:
        return "No available slots found."

    return "\n".join(
        f"- Slot {s['id']}: {s['date']} "
        f"at {str(s['start'])[:5]}"
        for s in slots[:limit]
    )


def find_slot(draft, doctor_id):
    day = date_value(draft.get("date"))

    if not day and not draft.get("slot_id"):
        return None, "Which date would you prefer?"

    if day:
        days = [day]
    else:
        today = datetime.now(TZ).date()
        days = [
            (today + timedelta(days=i)).isoformat()
            for i in range(30)
        ]

    requested_time = time_value(draft.get("time"))
    requested_id = draft.get("slot_id")

    alternatives = []

    for selected_day in days:
        slots = slot_list(doctor_id, selected_day)
        alternatives.extend(slots)

        for slot in slots:
            if requested_id:
                if int(slot["id"]) == int(requested_id):
                    return slot, None
            elif requested_time:
                if str(slot["start"])[:5] == requested_time:
                    return slot, None

    if requested_id:
        return None, (
            "That slot is unavailable. "
            "Please select another slot."
        )

    if not requested_time:
        return None, (
            "Please choose an available time:\n"
            + format_slots(alternatives)
        )

    return None, (
        f"The requested time {requested_time} "
        "is unavailable.\nAvailable alternatives:\n"
        + format_slots(alternatives)
    )


def process(message, draft):
    """Handle one message and preserve appointment state."""

    d = dict(draft or {})

    try:
        extracted = extract(message, d)

        action = extracted.get("action")

        # A new explicit operation replaces an old one.
        if action and action != "help":
            previous = d.get("action")

            if previous and action != previous:
                if not (
                    previous == "book"
                    and action == "register"
                ):
                    d = {}

            d["action"] = action

        # Merge only explicitly supplied information.
        for key, value in extracted.items():
            if (
                key != "action"
                and value is not None
                and value != ""
            ):
                d[key] = value

        # Correctly extract patient ID and phone from messages
        match = re.fullmatch(r"\s*(\d+)\s*,\s*(\d{10})\s*", message.strip())

        if match and d.get("action") in ("view", "book", "update", "cancel"):
            d["patient_id"] = int(match.group(1))
            d["phone"] = match.group(2)

        if d.get("not_registered"):
            d["action"] = "register"
            d.pop("not_registered", None)
            d["return_to_booking"] = bool(
                draft.get("action") == "book"
            )

        action = d.get("action", "help")

        if action == "help":
            return {
                "draft": d,
                "confirm": None,
                "answer": (
                    "I can help you find doctors, "
                    "register patients, book, view, "
                    "reschedule or cancel appointments."
                )
            }

        if action == "register":
            missing = [
                key for key in ("name", "age", "phone")
                if not d.get(key)
            ]

            if missing:
                answer = (
                    "To register, please provide: "
                    + ", ".join(missing) + "."
                )
            else:
                result = call(
                    "POST",
                    "/patients/",
                    json={
                        "name": str(d["name"]),
                        "age": int(d["age"]),
                        "phone": str(d["phone"])
                    }
                )

                d["patient_id"] = result["patient_id"]

                if d.get("return_to_booking"):
                    d["action"] = "book"
                    answer = (
                        "Registration successful! "
                        f"Your patient ID is {d['patient_id']}. "
                        "Let's continue your appointment booking."
                    )
                else:
                    d = {}
                    answer = (
                        "Registration successful! "
                        f"Your patient ID is "
                        f"{result['patient_id']}."
                    )

            return {
                "draft": d,
                "confirm": None,
                "answer": answer
            }

        if action == "doctors":
            matches = doctors(d)

            if not matches:
                answer = "No matching doctors found."
            else:
                answer = "Matching doctors:\n" + "\n".join(
                    f"- ID {doc['id']}: {doc['name']} "
                    f"({doc.get('department', 'Unknown')})"
                    for doc in matches[:20]
                )

            return {
                "draft": d,
                "confirm": None,
                "answer": answer
            }

        if action in ("book", "slots"):
            if not (
                d.get("doctor_id")
                or d.get("doctor_name")
                or d.get("department")
            ):
                answer = (
                    "Which doctor or department "
                    "would you prefer?"
                )
            else:
                matches = doctors(d)

                if not matches:
                    answer = "No matching doctor found."

                elif len(matches) > 1:
                    answer = (
                        "Please choose a doctor:\n"
                        + "\n".join(
                            f"- ID {doc['id']}: {doc['name']}"
                            for doc in matches[:15]
                        )
                    )

                else:
                    doctor = matches[0]
                    d["doctor_id"] = doctor["id"]
                    d["doctor_name"] = doctor["name"]

                    if action == "slots" and not d.get("date"):
                        answer = (
                            "Which date would you like "
                            "to check?"
                        )
                    else:
                        slot, error = find_slot(
                            d, doctor["id"]
                        )

                        if error:
                            answer = error

                        elif action == "slots":
                            answer = (
                                f"Available slot: "
                                f"{slot['date']} at "
                                f"{str(slot['start'])[:5]}, "
                                f"slot ID {slot['id']}."
                            )

                        else:
                            d["slot_id"] = slot["id"]
                            d["date"] = slot["date"]
                            d["time"] = str(slot["start"])[:5]

                            if not d.get("patient_id"):
                                answer = (
                                    "Please provide your "
                                    "patient ID. If you are "
                                    "not registered, tell me."
                                )
                            elif not d.get("phone"):
                                answer = (
                                    "Please provide your "
                                    "registered phone number."
                                )
                            else:
                                verify(d)

                                summary = (
                                    f"Book {doctor['name']} "
                                    f"on {d['date']} at "
                                    f"{d['time']} for patient "
                                    f"{d['patient_id']}?"
                                )

                                return {
                                    "draft": d,
                                    "confirm": {
                                        "action": "book",
                                        "summary": summary
                                    },
                                    "answer": summary
                                }

            return {
                "draft": d,
                "confirm": None,
                "answer": answer
            }

        if action == "view":
            if not d.get("patient_id") or not d.get("phone"):
                answer = (
                    "Please provide your patient ID "
                    "and registered phone number."
                )
            else:
                verify(d)
                rows = call(
                    "GET",
                    f"/appointments/patient/{d['patient_id']}",
                    params={"phone": d["phone"]}
                )

                answer = (
                    json.dumps(rows, indent=2)
                    if rows else "No appointments found."
                )

            return {
                "draft": d,
                "confirm": None,
                "answer": answer
            }

        if action in ("update", "cancel"):
            needed = ["patient_id", "phone", "appointment_id"]

            if action == "update":
                needed.append("new_slot_id")

            missing = [
                key for key in needed if not d.get(key)
            ]

            if missing:
                return {
                    "draft": d,
                    "confirm": None,
                    "answer": (
                        "Please provide: "
                        + ", ".join(missing) + "."
                    )
                }

            verify(d)

            old = call(
                "GET",
                f"/appointments/{d['appointment_id']}",
                params={
                    "patient_id": d["patient_id"],
                    "phone": d["phone"]
                }
            )

            if old.get("status") != "booked":
                raise ValueError(
                    "This appointment is not active."
                )

            if action == "update":
                slots = slot_list(
                    old["doctor_id"],
                    date_value(d.get("date"))
                    or (
                        datetime.now(TZ).date()
                    ).isoformat()
                )

                if not any(
                    int(s["id"]) == int(d["new_slot_id"])
                    for s in slots
                ):
                    raise ValueError(
                        "The requested new slot is unavailable."
                    )

            summary = (
                f"Cancel appointment {d['appointment_id']}?"
                if action == "cancel"
                else (
                    f"Reschedule appointment "
                    f"{d['appointment_id']} to "
                    f"slot {d['new_slot_id']}?"
                )
            )

            return {
                "draft": d,
                "confirm": {
                    "action": action,
                    "summary": summary
                },
                "answer": summary
            }

        return {
            "draft": d,
            "confirm": None,
            "answer": "How can I help with your appointment?"
        }

    except Exception as error:
        return {
            "draft": d,
            "confirm": None,
            "answer": (
                "I couldn't complete that request: "
                + str(error)
            )
        }


def commit(draft, action):
    """Execute a confirmed appointment operation."""

    verify(draft)

    patient_id = positive(
        draft["patient_id"], "Patient ID"
    )
    phone = str(draft["phone"])

    if action == "book":
        result = call(
            "POST",
            "/appointments/",
            json={
                "patient_id": patient_id,
                "phone": phone,
                "doctor_id": positive(
                    draft["doctor_id"], "Doctor ID"
                ),
                "slot_id": positive(
                    draft["slot_id"], "Slot ID"
                ),
                "reason": str(
                    draft.get("reason") or ""
                )
            }
        )

        return (
            "Appointment booked successfully!\n"
            + json.dumps(result, indent=2)
        )

    if action == "update":
        result = call(
            "PUT",
            f"/appointments/{positive(draft['appointment_id'], 'Appointment ID')}",
            json={
                "patient_id": patient_id,
                "phone": phone,
                "new_slot_id": positive(
                    draft["new_slot_id"], "Slot ID"
                )
            }
        )

        return (
            "Appointment rescheduled successfully!\n"
            + json.dumps(result, indent=2)
        )

    if action == "cancel":
        result = call(
            "DELETE",
            f"/appointments/{positive(draft['appointment_id'], 'Appointment ID')}",
            params={
                "patient_id": patient_id,
                "phone": phone
            }
        )

        return (
            "Appointment cancelled successfully!\n"
            + json.dumps(result, indent=2)
        )

    raise ValueError("Unsupported appointment operation.")
