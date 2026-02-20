import mysql.connector
from typing import Dict, Any

# Configure MySQL connection (match notebook settings)
conn = mysql.connector.connect(
	host="localhost",
	user="root",
	password="1234",
	database="escola"
)

# Helper DB functions
def get_user(user_id: int):
	cur = conn.cursor()
	cur.execute("SELECT id, name, role FROM users WHERE id=%s", (user_id,))
	row = cur.fetchone()
	if row:
		return {"id": row[0], "name": row[1], "role": row[2]}
	return None


def get_grades_by_student(requester_id: int, target_student_id: int):
	cur = conn.cursor()
	cur.execute("SELECT role FROM users WHERE id=%s", (requester_id,))
	role_row = cur.fetchone()
	if not role_row:
		return "ERROR: Requester not found."
	role = role_row[0]
	if role == "student" and requester_id != target_student_id:
		return "ERROR: Students can only see their own grades."
	cur.execute(
		"SELECT disciplina_id, modulo, descricao, valor, date FROM avaliacoes WHERE user_id=%s",
		(target_student_id,)
	)
	return cur.fetchall()


def get_grade_summary(requester_id: int, target_student_id: int):
	cur = conn.cursor()
	cur.execute("SELECT role FROM users WHERE id=%s", (requester_id,))
	role_row = cur.fetchone()
	if not role_row:
		return "ERROR: Requester not found."
	role = role_row[0]
	if role == "student" and requester_id != target_student_id:
		return "ERROR: Students can only see their own grades."
	cur.execute(
		"SELECT AVG(valor) FROM avaliacoes WHERE user_id=%s",
		(target_student_id,)
	)
	avg_row = cur.fetchone()
	return {"average": float(avg_row[0]) if avg_row and avg_row[0] is not None else None}


def get_class_report(requester_id: int, turma_id: int):
	cur = conn.cursor()
	cur.execute("SELECT role FROM users WHERE id=%s", (requester_id,))
	role_row = cur.fetchone()
	if not role_row:
		return "ERROR: Requester not found."
	role = role_row[0]
	if role != "teacher":
		return "ERROR: Only teachers can view class reports."
	cur.execute(
		"SELECT user_id, AVG(valor) FROM avaliacoes WHERE turma_id=%s GROUP BY user_id",
		(turma_id,)
	)
	return cur.fetchall()

# Pipeline helpers and pipeline functions

def load_user_context(state: Dict[str, Any]) -> Dict[str, Any]:
	user = get_user(state.get("user_id"))
	state["role"] = user.get("role", "student") if user else "student"
	return state


def guardrail_pre(state: Dict[str, Any]) -> Dict[str, Any]:
	text = state.get("message", "").lower()
	delete_keywords = ["apagar", "apaga", "apagando", "delete", "deletar", "deleta",
					   "deletando", "remover", "remove", "removendo"]
	if any(k in text for k in delete_keywords):
		state["response"] = "⛔ DELETE OPERATION FORBIDDEN: Deleting grades is completely prohibited for all users, regardless of role."
		return state
	if state.get("role") == "student" and ("notas do" in text or "notas de" in text):
		state["response"] = "You cannot access other students' grades."
		return state
	return state


def parse_intent(state: Dict[str, Any]) -> Dict[str, Any]:
	text = state.get("message", "").lower()
	if "adiciona" in text:
		state["intent"] = "ADD_GRADE"
	elif "relatório" in text:
		state["intent"] = "CLASS_REPORT"
	elif "média" in text:
		state["intent"] = "SUMMARY"
	elif "nota" in text:
		state["intent"] = "QUERY_GRADES"
	else:
		state["intent"] = "FALLBACK"
	return state


def enforce_student_override(state: Dict[str, Any]) -> Dict[str, Any]:
	try:
		intent = state.get("intent")
		requester_id = state.get("user_id")
		if intent in ["QUERY_GRADES", "SUMMARY"]:
			cur = conn.cursor()
			cur.execute("SELECT role FROM users WHERE id=%s", (requester_id,))
			role_row = cur.fetchone()
			role = role_row[0] if role_row else "student"
			if role == "student":
				state["target_student_id"] = requester_id
			else:
				state["target_student_id"] = state.get("entities", {}).get("student_id")
	except Exception as e:
		state["response"] = f"Erro ao aplicar override de aluno: {str(e)}"
	return state


def execute_tools(state: Dict[str, Any]) -> Dict[str, Any]:
	intent = state.get("intent")
	target_id = state.get("target_student_id", state.get("user_id"))
	if intent == "QUERY_GRADES":
		state["tool_result"] = get_grades_by_student(state.get("user_id"), target_id)
	elif intent == "SUMMARY":
		state["tool_result"] = get_grade_summary(state.get("user_id"), target_id)
	elif intent == "CLASS_REPORT":
		state["tool_result"] = get_class_report(state.get("user_id"), 1)
	return state


def final_response(state: Dict[str, Any]) -> Dict[str, Any]:
	if "response" not in state:
		state["response"] = f"Result: {state.get('tool_result', 'Sem resultado')}"
	return state


# Exported names
__all__ = [
	"conn",
	"get_user",
	"get_grades_by_student",
	"get_grade_summary",
	"get_class_report",
	"load_user_context",
	"guardrail_pre",
	"parse_intent",
	"enforce_student_override",
	"execute_tools",
	"final_response",
]