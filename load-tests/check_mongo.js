const n = db.orders.countDocuments({});
const s = db.orders.aggregate([{ $group: { _id: null, s: { $sum: "$total_amount" } } }]).toArray()[0].s;
print("pedidos: " + n);
print("soma: " + s.toString());
