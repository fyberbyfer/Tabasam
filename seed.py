
from app import app, db
from models import User, Parcel, Item
from config import Config
from datetime import datetime, timedelta
import random

def seed_data():
    with app.app_context():
        # Clear existing data
        db.drop_all()
        db.create_all()

        # Create Users
        users = []
        offices = Config.OFFICES
        roles = Config.ROLES
        for i in range(1, 6):
            user = User(
                username=f'user{i}',
                office=random.choice(offices),
                role=random.choice(roles)
            )
            user.set_password(f'password{i}')
            users.append(user)
            db.session.add(user)

        # Create an admin user if it doesn't exist
        if not User.query.filter_by(username='admin').first():
            admin = User(username='admin', office='Nairobi', role='admin')
            admin.set_password('admin')
            db.session.add(admin)
        
        db.session.commit()

        # Create Parcels
        parcels = []
        for i in range(1, 21):
            origin = random.choice(offices)
            destination = random.choice([o for o in offices if o != origin])
            
            sender_name = f'Sender {i}'
            recipient_name = f'Recipient {i}'
            
            parcel = Parcel(
                receipt_no=f'TAB{random.randint(10000, 99999)}',
                origin=origin,
                destination=destination,
                sender_name=sender_name,
                sender_phone=f'07{random.randint(10000000, 99999999)}',
                recipient_name=recipient_name,
                recipient_phone=f'07{random.randint(10000000, 99999999)}',
                payment=random.choice(Config.PAYMENT_METHODS),
                cost=0,  # Will be calculated based on items
                user_id=random.choice(users).id,
                date=datetime.utcnow() - timedelta(days=random.randint(0, 30))
            )

            # Create Items for each parcel
            items = []
            total_cost = 0
            for j in range(random.randint(1, 4)):
                item_name = f'Item {j+1}'
                quantity = random.randint(1, 5)
                value = random.uniform(50.0, 500.0)
                total_cost += quantity * value
                
                item = Item(
                    name=item_name,
                    quantity=quantity,
                    value=value,
                    parcel=parcel
                )
                items.append(item)
            
            parcel.cost = total_cost
            parcel.items = items
            parcels.append(parcel)
            db.session.add(parcel)

        db.session.commit()
        print('Database seeded successfully!')

if __name__ == '__main__':
    seed_data()
