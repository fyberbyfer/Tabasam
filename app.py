
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, send_file
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_wtf.csrf import CSRFProtect
from models import db, User, Parcel, Item
from config import Config
import random
import secrets
from datetime import datetime, timedelta
from sqlalchemy import or_
from pyngrok import ngrok
import pandas as pd
from weasyprint import HTML
import io
import atexit

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)
csrf = CSRFProtect(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def init_database():
    with app.app_context():
        db.create_all()
        if not User.query.filter_by(username='admin').first():
            admin = User(username='admin', office='Nairobi', role='admin')
            admin.set_password('admin')
            db.session.add(admin)
            db.session.commit()
            print('=' * 60)
            print('IMPORTANT: Default admin account created!')
            print(f'Username: admin')
            print(f'Password: admin')
            print('Please change this password immediately after first login.')
            print('=' * 60)

@app.route('/', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user)
            session['username'] = user.username
            session['office'] = user.office
            session['role'] = user.role
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password', 'danger')
    
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    session.clear()
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    search_query = request.args.get('search', '')
    query = Parcel.query

    if search_query:
        query = query.filter(
            or_(
                Parcel.receipt_no.ilike(f'%{search_query}%'),
                Parcel.sender_name.ilike(f'%{search_query}%'),
                Parcel.recipient_name.ilike(f'%{search_query}%'),
                Parcel.sender_phone.ilike(f'%{search_query}%'),
                Parcel.recipient_phone.ilike(f'%{search_query}%')
            )
        )

    if current_user.role != 'admin':
        query = query.filter(
            (Parcel.origin == current_user.office) | (Parcel.destination == current_user.office)
        )

    parcels = query.order_by(Parcel.date.desc()).all()
        
    return render_template('dashboard.html', 
                         parcels=parcels,
                         user=current_user.username,
                         role=current_user.role,
                         office=current_user.office,
                         search_query=search_query)

@app.route('/new_parcel', methods=['GET', 'POST'])
@login_required
def new_parcel():
    if request.method == 'POST':
        data = request.form
        destination = data.get('destination_office')
        
        if current_user.role == 'admin':
            origin = data.get('origin_office')
        else:
            origin = current_user.office
            if destination == origin:
                flash('Destination cannot be the same as the origin office.', 'danger')
                return redirect(url_for('new_parcel'))

        receipt_no = 'TAB' + str(random.randint(10000, 99999))
        while Parcel.query.filter_by(receipt_no=receipt_no).first():
            receipt_no = 'TAB' + str(random.randint(10000, 99999))
        
        total_cost = 0
        items_data = zip(data.getlist('item_name'), data.getlist('quantity'), data.getlist('value'))
        items = []
        for name, qty_str, val_str in items_data:
            if name and qty_str and val_str:
                qty = int(qty_str)
                val = float(val_str)
                total_cost += qty * val
                items.append(Item(name=name, quantity=qty, value=val))

        if not items:
            flash('At least one item is required.', 'danger')
            return redirect(url_for('new_parcel'))

        parcel = Parcel(
            receipt_no=receipt_no,
            origin=origin,
            destination=destination,
            sender_name=data.get('sender_name'),
            sender_phone=data.get('sender_phone'),
            recipient_name=data.get('recipient_name'),
            recipient_phone=data.get('recipient_phone'),
            payment=data.get('payment_method'),
            cost=total_cost,
            user_id=current_user.id,
            items=items
        )
        
        db.session.add(parcel)
        db.session.commit()
        
        flash(f'Parcel created successfully! Receipt: {receipt_no}', 'success')
        return redirect(url_for('receipt', receipt_no=receipt_no))
    
    destination_offices = Config.OFFICES
    if current_user.role != 'admin':
        destination_offices = [o for o in Config.OFFICES if o != current_user.office]
        
    return render_template('new_parcel.html', 
                         offices=Config.OFFICES,
                         destination_offices=destination_offices,
                         payment_methods=Config.PAYMENT_METHODS)

@app.route('/receipt/<receipt_no>')
@login_required
def receipt(receipt_no):
    parcel = Parcel.query.filter_by(receipt_no=receipt_no).first_or_404()
    return render_template('receipt.html', parcel=parcel)

@app.route('/track', methods=['GET', 'POST'])
@login_required
def track():
    parcel = None
    message = None
    
    if request.method == 'POST':
        receipt_no = request.form.get('receipt_no')
        if receipt_no:
            parcel = Parcel.query.filter_by(receipt_no=receipt_no).first()
            if not parcel:
                message = f'Parcel with receipt number "{receipt_no}" not found.'
        else:
            message = 'Please enter a receipt number.'
    
    return render_template('track.html', parcel=parcel, message=message)

@app.route('/edit_parcel/<int:parcel_id>', methods=['GET', 'POST'])
@login_required
def edit_parcel(parcel_id):
    if current_user.role != 'admin':
        flash('Access denied. Admin only.', 'danger')
        return redirect(url_for('dashboard'))
    
    parcel = Parcel.query.get_or_404(parcel_id)
    
    if request.method == 'POST':
        data = request.form
        
        parcel.origin = data.get('origin_office')
        parcel.destination = data.get('destination_office')
        parcel.sender_name = data.get('sender_name')
        parcel.sender_phone = data.get('sender_phone')
        parcel.recipient_name = data.get('recipient_name')
        parcel.recipient_phone = data.get('recipient_phone')
        parcel.payment = data.get('payment_method')
        
        for item in parcel.items:
            db.session.delete(item)

        total_cost = 0
        items_data = zip(data.getlist('item_name'), data.getlist('quantity'), data.getlist('value'))
        new_items = []
        for name, qty_str, val_str in items_data:
            if name and qty_str and val_str:
                qty = int(qty_str)
                val = float(val_str)
                total_cost += qty * val
                new_items.append(Item(name=name, quantity=qty, value=val))

        if not new_items:
            flash('At least one item is required.', 'danger')
            return render_template('edit_parcel.html', parcel=parcel, offices=Config.OFFICES, payment_methods=Config.PAYMENT_METHODS)
        
        parcel.items = new_items
        parcel.cost = total_cost

        db.session.commit()
        flash('Parcel updated successfully!', 'success')
        return redirect(url_for('dashboard'))
    
    return render_template('edit_parcel.html', 
                         parcel=parcel, 
                         offices=Config.OFFICES,
                         payment_methods=Config.PAYMENT_METHODS)

@app.route('/delete_parcel/<int:parcel_id>', methods=['POST'])
@login_required
def delete_parcel(parcel_id):
    if current_user.role != 'admin':
        flash('Access denied. Admin only.', 'danger')
        return redirect(url_for('dashboard'))
    
    parcel = Parcel.query.get_or_404(parcel_id)
    db.session.delete(parcel)
    db.session.commit()
    flash('Parcel deleted successfully!', 'success')
    return redirect(url_for('dashboard'))

@app.route('/new_user', methods=['GET', 'POST'])
@login_required
def new_user():
    if current_user.role != 'admin':
        flash('Access denied. Admin only.', 'danger')
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        office = request.form.get('office')
        role = request.form.get('role')
        
        if not all([username, password, office, role]):
            flash('All fields are required.', 'danger')
        elif User.query.filter_by(username=username).first():
            flash('Username already exists.', 'danger')
        else:
            user = User(username=username, office=office, role=role)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            flash('User created successfully!', 'success')
            return redirect(url_for('manage_users'))
    
    return render_template('new_user.html', 
                         offices=Config.OFFICES, 
                         roles=Config.ROLES)

@app.route('/manage_users')
@login_required
def manage_users():
    if current_user.role != 'admin':
        flash('Access denied. Admin only.', 'danger')
        return redirect(url_for('dashboard'))
    
    users = User.query.all()
    return render_template('manage_users.html', users=users)

@app.route('/edit_user/<int:user_id>', methods=['GET', 'POST'])
@login_required
def edit_user(user_id):
    if current_user.role != 'admin':
        flash('Access denied. Admin only.', 'danger')
        return redirect(url_for('dashboard'))
    
    user = User.query.get_or_404(user_id)
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        office = request.form.get('office')
        role = request.form.get('role')
        
        if not all([username, office, role]):
            flash('Username, office, and role are required.', 'danger')
        else:
            existing = User.query.filter_by(username=username).filter(User.id != user_id).first()
            if existing:
                flash('Username already exists for another user.', 'danger')
            else:
                user.username = username
                user.office = office
                user.role = role
                if password:
                    user.set_password(password)
                db.session.commit()
                flash('User updated successfully!', 'success')
                return redirect(url_for('manage_users'))
    
    return render_template('edit_user.html', 
                         user=user, 
                         offices=Config.OFFICES, 
                         roles=Config.ROLES)

@app.route('/delete_user/<int:user_id>', methods=['POST'])
@login_required
def delete_user(user_id):
    if current_user.role != 'admin':
        flash('Access denied. Admin only.', 'danger')
        return redirect(url_for('dashboard'))
    
    user = User.query.get_or_404(user_id)
    
    if user.id == current_user.id:
        flash('You cannot delete your own account!', 'danger')
        return redirect(url_for('manage_users'))
    
    db.session.delete(user)
    db.session.commit()
    flash('User deleted successfully!', 'success')
    return redirect(url_for('manage_users'))

def get_report_data(filters):
    query = Parcel.query
    
    start_date = filters.get('start_date')
    end_date = filters.get('end_date')
    from_office = filters.get('from_office')
    to_office = filters.get('to_office')
    payment_method = filters.get('payment_method')
    user = filters.get('user')

    if start_date:
        start_datetime = datetime.strptime(start_date, '%Y-%m-%d')
        query = query.filter(Parcel.date >= start_datetime)
    
    if end_date:
        end_datetime = datetime.strptime(end_date, '%Y-%m-%d') + timedelta(days=1)
        query = query.filter(Parcel.date < end_datetime)
    
    if from_office:
        query = query.filter(Parcel.origin == from_office)

    if to_office:
        query = query.filter(Parcel.destination == to_office)

    if payment_method:
        query = query.filter(Parcel.payment == payment_method)
    
    if user:
        user_obj = User.query.filter_by(username=user).first()
        if user_obj:
            query = query.filter(Parcel.user_id == user_obj.id)
            
    return query.order_by(Parcel.date.desc()).all()

@app.route('/reports', methods=['GET', 'POST'])
@login_required
def reports():
    if current_user.role != 'admin':
        flash('Access denied. Admin only.', 'danger')
        return redirect(url_for('dashboard'))
    
    filters = {}
    report_data = None
    
    if request.method == 'POST':
        filters = {
            'start_date': request.form.get('start_date'),
            'end_date': request.form.get('end_date'),
            'from_office': request.form.get('from_office'),
            'to_office': request.form.get('to_office'),
            'payment_method': request.form.get('payment_method'),
            'user': request.form.get('user')
        }
        report_data = get_report_data(filters)
    
    total_cost = sum(p.cost for p in report_data) if report_data else 0
    total_parcels = len(report_data) if report_data else 0
    
    destination_stats = {}
    if report_data:
        for parcel in report_data:
            if parcel.destination not in destination_stats:
                destination_stats[parcel.destination] = {'count': 0, 'total': 0}
            destination_stats[parcel.destination]['count'] += 1
            destination_stats[parcel.destination]['total'] += parcel.cost
    
    offices = Config.OFFICES
    users = User.query.all()
    payment_methods = Config.PAYMENT_METHODS
    
    return render_template('reports.html',
                         report_data=report_data,
                         filters=filters,
                         offices=offices,
                         users=users,
                         payment_methods=payment_methods,
                         total_cost=total_cost,
                         total_parcels=total_parcels,
                         destination_stats=destination_stats)

@app.route('/export/reports')
@login_required
def export_reports():
    if current_user.role != 'admin':
        flash('Access denied. Admin only.', 'danger')
        return redirect(url_for('dashboard'))

    filters = {
        'start_date': request.args.get('start_date'),
        'end_date': request.args.get('end_date'),
        'from_office': request.args.get('from_office'),
        'to_office': request.args.get('to_office'),
        'payment_method': request.args.get('payment_method'),
        'user': request.args.get('user')
    }
    
    parcels = get_report_data(filters)
    export_format = request.args.get('format')
    
    if not parcels:
        flash('No data to export for the selected filters.', 'info')
        return redirect(url_for('reports'))

    if export_format == 'pdf':
        html = render_template('report_export.html', parcels=parcels, filters=filters)
        pdf = HTML(string=html).write_pdf()
        return send_file(io.BytesIO(pdf), mimetype='application/pdf', as_attachment=True, download_name='report.pdf')

    elif export_format == 'excel':
        data = [{
            'Receipt No': p.receipt_no,
            'Date': p.date.strftime('%Y-%m-%d %H:%M'),
            'Origin': p.origin,
            'Destination': p.destination,
            'Sender': p.sender_name,
            'Recipient': p.recipient_name,
            'Cost': p.cost,
            'Payment': p.payment,
            'Status': p.status,
            'User': p.created_by.username
        } for p in parcels]
        df = pd.DataFrame(data)
        
        excel_buffer = io.BytesIO()
        df.to_excel(excel_buffer, index=False, sheet_name='Report')
        excel_buffer.seek(0)
        
        return send_file(excel_buffer, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', as_attachment=True, download_name='report.xlsx')

    elif export_format == 'print':
        return render_template('report_export_print.html', parcels=parcels, filters=filters)

    else:
        flash('Invalid export format.', 'danger')
        return redirect(url_for('reports'))


@app.route('/api/parcels')
@login_required
def api_parcels():
    parcels = Parcel.query.all()
    return jsonify([p.to_dict() for p in parcels])

@app.route('/api/parcels/<receipt_no>')
@login_required
def api_parcel_detail(receipt_no):
    parcel = Parcel.query.filter_by(receipt_no=receipt_no).first()
    if not parcel:
        return jsonify({'error': 'Parcel not found'}), 404
    
    return jsonify(parcel.to_dict())

@app.route('/incoming')
@login_required
def incoming():
    search_query = request.args.get('search', '')
    query = Parcel.query

    if search_query:
        query = query.filter(
            or_(
                Parcel.receipt_no.ilike(f'%{search_query}%'),
                Parcel.sender_name.ilike(f'%{search_query}%'),
                Parcel.sender_phone.ilike(f'%{search_query}%')
            )
        )

    if current_user.role == 'admin':
        incoming_parcels = query.order_by(Parcel.date.desc()).all()
    else:
        incoming_parcels = query.filter_by(destination=current_user.office).order_by(Parcel.date.desc()).all()

    return render_template('incoming.html', parcels=incoming_parcels, search_query=search_query)

@app.route('/outgoing')
@login_required
def outgoing():
    search_query = request.args.get('search', '')
    query = Parcel.query

    if search_query:
        query = query.filter(
            or_(
                Parcel.receipt_no.ilike(f'%{search_query}%'),
                Parcel.recipient_name.ilike(f'%{search_query}%'),
                Parcel.recipient_phone.ilike(f'%{search_query}%')
            )
        )

    if current_user.role == 'admin':
        outgoing_parcels = query.order_by(Parcel.date.desc()).all()
    else:
        outgoing_parcels = query.filter_by(origin=current_user.office).order_by(Parcel.date.desc()).all()
        
    return render_template('outgoing.html', parcels=outgoing_parcels, search_query=search_query)

@app.route('/dispatch/<int:parcel_id>', methods=['POST'])
@login_required
def dispatch(parcel_id):
    parcel = Parcel.query.get_or_404(parcel_id)
    new_status = request.form.get('status')
    
    if new_status in ['Arrived', 'Picked Up']:
        parcel.status = new_status
        db.session.commit()
        flash(f'Parcel {parcel.receipt_no} status updated to {new_status}', 'success')
    else:
        flash('Invalid status update.', 'danger')
        
    return redirect(url_for('incoming'))

@app.route('/export/outgoing')
@login_required
def export_outgoing():
    export_date_str = request.args.get('date')
    export_format = request.args.get('format')

    if not export_date_str:
        flash('Please select a date.', 'danger')
        return redirect(url_for('outgoing'))

    try:
        export_date = datetime.strptime(export_date_str, '%Y-%m-%d').date()
    except ValueError:
        flash('Invalid date format. Please use YYYY-MM-DD.', 'danger')
        return redirect(url_for('outgoing'))

    query = Parcel.query.filter(
        db.func.date(Parcel.date) == export_date,
        Parcel.origin == current_user.office
    )

    if current_user.role == 'admin':
        query = Parcel.query.filter(db.func.date(Parcel.date) == export_date)

    parcels = query.order_by(Parcel.date.desc()).all()

    if not parcels:
        flash(f'No outgoing parcels found for {export_date_str}.', 'info')
        return redirect(url_for('outgoing'))

    if export_format == 'pdf':
        html = render_template('delivery_note.html', parcels=parcels, date=export_date_str)
        pdf = HTML(string=html).write_pdf()
        return send_file(io.BytesIO(pdf), mimetype='application/pdf', as_attachment=True, download_name=f'delivery_note_{export_date_str}.pdf')

    elif export_format == 'excel':
        data = [{
            'Receipt No': p.receipt_no,
            'Date': p.date.strftime('%Y-%m-%d %H:%M'),
            'Origin': p.origin,
            'Destination': p.destination,
            'Sender': p.sender_name,
            'Recipient': p.recipient_name,
            'Cost': p.cost,
            'Status': p.status
        } for p in parcels]
        df = pd.DataFrame(data)
        
        excel_buffer = io.BytesIO()
        df.to_excel(excel_buffer, index=False, sheet_name='Delivery Note')
        excel_buffer.seek(0)
        
        return send_file(excel_buffer, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', as_attachment=True, download_name=f'delivery_note_{export_date_str}.xlsx')

    elif export_format == 'print':
        return render_template('delivery_note_print.html', parcels=parcels, date=export_date_str)

    else:
        flash('Invalid export format.', 'danger')
        return redirect(url_for('outgoing'))

def shutdown_ngrok():
    print("Shutting down ngrok tunnels.")
    for tunnel in ngrok.get_tunnels():
        ngrok.disconnect(tunnel.public_url)

if __name__ == '__main__':
    init_database()
    
    # Register the shutdown function
    atexit.register(shutdown_ngrok)

    try:
        # Disconnect any existing tunnels
        for tunnel in ngrok.get_tunnels():
            ngrok.disconnect(tunnel.public_url)
    except Exception as e:
        print(f"No existing ngrok tunnels to disconnect: {e}")

    # Start a new tunnel
    public_url = ngrok.connect(5012)
    print("🌍 Public URL:", public_url)
    
    print("🔥 Tabasamu Logistics Flask running...")
    app.run(port=5012)
