// mongo-init.js - colecao orders com validacao $jsonSchema (4 niveis, Figura 3).
// Somente ASCII, para nao sofrer com a codificacao do PowerShell.
// Executar com: mongosh ecommerce --file mongo-init.js

db = db.getSiblingDB("ecommerce");
db.orders.drop();

const INT = ["int", "long"];

db.createCollection("orders", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: [
        "_id", "status", "subtotal", "discount_amount", "shipping_cost",
        "total_amount", "payment_method", "payment_status", "created_at",
        "updated_at", "customer", "items", "status_history"
      ],
      properties: {
        // Nivel 1: documento raiz (_id inteiro = orders.id do MySQL)
        _id: { bsonType: INT },
        status: { enum: ["pending", "processing", "shipped", "delivered", "cancelled"] },
        subtotal: { bsonType: "decimal" },
        discount_amount: { bsonType: "decimal" },
        shipping_cost: { bsonType: "decimal" },
        total_amount: { bsonType: "decimal" },
        notes: { bsonType: ["string", "null"] },
        payment_method: { enum: ["credit_card", "debit_card", "pix", "boleto"] },
        payment_status: { enum: ["pending", "approved", "refused", "refunded"] },
        created_at: { bsonType: "date" },
        updated_at: { bsonType: "date" },

        // Nivel 2: subdocumento do cliente (com o endereco de entrega)
        customer: {
          bsonType: "object",
          required: ["customer_id", "name", "email", "phone", "document_number", "shipping_address"],
          properties: {
            customer_id: { bsonType: INT },
            name: { bsonType: "string" },
            email: { bsonType: "string" },
            phone: { bsonType: "string" },
            document_number: { bsonType: "string" },
            shipping_address: {
              bsonType: "object",
              required: ["street", "number", "district", "city", "state_code", "postal_code", "country_code"],
              properties: {
                street: { bsonType: "string" },
                number: { bsonType: "string" },
                complement: { bsonType: ["string", "null"] },
                district: { bsonType: "string" },
                city: { bsonType: "string" },
                state_code: { bsonType: "string" },
                postal_code: { bsonType: "string" },
                country_code: { bsonType: "string" }
              }
            }
          }
        },

        // Nivel 2: snapshot parcial do cupom (opcional)
        coupon: {
          bsonType: ["object", "null"],
          required: ["code", "discount_type", "discount_value", "min_order_amount"],
          properties: {
            code: { bsonType: "string" },
            discount_type: { enum: ["percentage", "fixed"] },
            discount_value: { bsonType: "decimal" },
            min_order_amount: { bsonType: "decimal" }
          }
        },

        // Nivel 3: array de itens, cada um com o snapshot do produto (nivel 4)
        items: {
          bsonType: "array",
          minItems: 1,
          items: {
            bsonType: "object",
            required: ["order_item_id", "product_id", "quantity", "unit_price_at_purchase",
                       "discount_applied", "line_total", "product_snapshot"],
            properties: {
              order_item_id: { bsonType: INT },
              product_id: { bsonType: INT },
              quantity: { bsonType: INT },
              unit_price_at_purchase: { bsonType: "decimal" },
              discount_applied: { bsonType: "decimal" },
              line_total: { bsonType: "decimal" },
              product_snapshot: {
                bsonType: "object",
                required: ["product_id", "category_id", "sku", "name", "category"],
                properties: {
                  product_id: { bsonType: INT },
                  category_id: { bsonType: INT },
                  sku: { bsonType: "string" },
                  name: { bsonType: "string" },
                  category: { bsonType: "string" }
                }
              }
            }
          }
        },

        // Nivel 3: historico de status
        status_history: {
          bsonType: "array",
          minItems: 1,
          items: {
            bsonType: "object",
            required: ["status_id", "status", "changed_at"],
            properties: {
              status_id: { bsonType: INT },
              status: { enum: ["pending", "processing", "shipped", "delivered", "cancelled"] },
              changed_at: { bsonType: "date" },
              changed_by: { bsonType: ["int", "long", "null"] },
              notes: { bsonType: ["string", "null"] }
            }
          }
        }
      }
    }
  },
  validationLevel: "strict",
  validationAction: "error"
});

// Indice equivalente ao indice de chave estrangeira orders.user_id do MySQL,
// criado antes da carga para manter paridade com o InnoDB.
db.orders.createIndex({ "customer.customer_id": 1 }, { name: "idx_customer_id" });

print("Colecao orders criada com validador $jsonSchema.");
printjson(db.orders.getIndexes());
