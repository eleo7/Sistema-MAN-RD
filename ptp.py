"""Calendar page. Scheduling data stays in the user's browser."""
from flask import Blueprint, render_template

ptp = Blueprint('ptp', __name__)


@ptp.get('/cronograma-ptp')
def calendar_page():
    return render_template('ptp.html')
