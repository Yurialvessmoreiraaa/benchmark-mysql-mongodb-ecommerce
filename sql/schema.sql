-- schema.sql - modelo relacional em 3FN (11 tabelas), conforme a Figura 1.
-- Somente ASCII, para nao sofrer com a codificacao do PowerShell.
-- Tabelas de dominio (statuses/methods) sao populadas pelo seed.py.

SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS order_statuses (
  id    TINYINT     NOT NULL PRIMARY KEY,
  label VARCHAR(30) NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS payment_methods (
  id    TINYINT     NOT NULL PRIMARY KEY,
  label VARCHAR(30) NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS payment_statuses (
  id    TINYINT     NOT NULL PRIMARY KEY,
  label VARCHAR(30) NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS product_categories (
  id        SMALLINT     NOT NULL AUTO_INCREMENT PRIMARY KEY,
  parent_id SMALLINT     NULL,
  name      VARCHAR(80)  NOT NULL,
  slug      VARCHAR(100) NOT NULL UNIQUE,
  CONSTRAINT fk_categories_parent FOREIGN KEY (parent_id) REFERENCES product_categories (id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS products (
  id             BIGINT        NOT NULL AUTO_INCREMENT PRIMARY KEY,
  category_id    SMALLINT      NOT NULL,
  sku            VARCHAR(40)   NOT NULL UNIQUE,
  name           VARCHAR(150)  NOT NULL,
  description    TEXT          NULL,
  price          DECIMAL(10,2) NOT NULL,
  cost_price     DECIMAL(10,2) NOT NULL,
  stock_quantity INT           NOT NULL DEFAULT 0,
  weight_kg      DECIMAL(6,3)  NOT NULL,
  is_active      TINYINT(1)    NOT NULL DEFAULT 1,
  created_at     DATETIME      NOT NULL,
  updated_at     DATETIME      NOT NULL,
  CONSTRAINT fk_products_category FOREIGN KEY (category_id) REFERENCES product_categories (id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS users (
  id              BIGINT       NOT NULL AUTO_INCREMENT PRIMARY KEY,
  name            VARCHAR(120) NOT NULL,
  email           VARCHAR(120) NOT NULL UNIQUE,
  phone           VARCHAR(30)  NOT NULL,
  document_number VARCHAR(20)  NOT NULL,
  password_hash   CHAR(60)     NOT NULL,
  is_active       TINYINT(1)   NOT NULL DEFAULT 1,
  created_at      DATETIME     NOT NULL,
  updated_at      DATETIME     NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS addresses (
  id           BIGINT      NOT NULL AUTO_INCREMENT PRIMARY KEY,
  user_id      BIGINT      NOT NULL,
  street       VARCHAR(150) NOT NULL,
  number       VARCHAR(20) NOT NULL,
  complement   VARCHAR(60) NULL,
  district     VARCHAR(80) NOT NULL,
  city         VARCHAR(80) NOT NULL,
  state_code   CHAR(2)     NOT NULL,
  postal_code  VARCHAR(12) NOT NULL,
  country_code CHAR(2)     NOT NULL,
  is_default   TINYINT(1)  NOT NULL DEFAULT 0,
  CONSTRAINT fk_addresses_user FOREIGN KEY (user_id) REFERENCES users (id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS coupons (
  id               INT           NOT NULL AUTO_INCREMENT PRIMARY KEY,
  code             VARCHAR(30)   NOT NULL UNIQUE,
  discount_type    ENUM('percentage','fixed') NOT NULL,
  discount_value   DECIMAL(10,2) NOT NULL,
  min_order_amount DECIMAL(10,2) NOT NULL,
  max_uses         INT           NOT NULL,
  used_count       INT           NOT NULL DEFAULT 0,
  valid_from       DATETIME      NOT NULL,
  valid_until      DATETIME      NOT NULL,
  is_active        TINYINT(1)    NOT NULL DEFAULT 1
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS orders (
  id                BIGINT         NOT NULL AUTO_INCREMENT PRIMARY KEY,
  user_id           BIGINT         NOT NULL,
  shipping_address_id BIGINT       NOT NULL,
  coupon_id         INT            NULL,
  status_id         TINYINT        NOT NULL,
  payment_method_id TINYINT        NOT NULL,
  payment_status_id TINYINT        NOT NULL,
  subtotal          DECIMAL(12,2)  NOT NULL,
  discount_amount   DECIMAL(12,2)  NOT NULL,
  shipping_cost     DECIMAL(12,2)  NOT NULL,
  total_amount      DECIMAL(12,2)  NOT NULL,
  notes             TEXT           NULL,
  created_at        DATETIME       NOT NULL,
  updated_at        DATETIME       NOT NULL,
  CONSTRAINT fk_orders_user    FOREIGN KEY (user_id)             REFERENCES users (id),
  CONSTRAINT fk_orders_address FOREIGN KEY (shipping_address_id) REFERENCES addresses (id),
  CONSTRAINT fk_orders_coupon  FOREIGN KEY (coupon_id)           REFERENCES coupons (id),
  CONSTRAINT fk_orders_status  FOREIGN KEY (status_id)           REFERENCES order_statuses (id),
  CONSTRAINT fk_orders_pmethod FOREIGN KEY (payment_method_id)   REFERENCES payment_methods (id),
  CONSTRAINT fk_orders_pstatus FOREIGN KEY (payment_status_id)   REFERENCES payment_statuses (id)
) ENGINE=InnoDB;

-- ON DELETE CASCADE: o DELETE /orders/{id} remove o pedido e seus filhos,
-- equivalente a remover um unico documento no MongoDB.
CREATE TABLE IF NOT EXISTS order_items (
  id                     BIGINT        NOT NULL AUTO_INCREMENT PRIMARY KEY,
  order_id               BIGINT        NOT NULL,
  product_id             BIGINT        NOT NULL,
  category_id_snapshot   SMALLINT      NOT NULL,
  sku_snapshot           VARCHAR(40)   NOT NULL,
  product_name_snapshot  VARCHAR(150)  NOT NULL,
  quantity               INT           NOT NULL,
  unit_price_at_purchase DECIMAL(10,2) NOT NULL,
  discount_applied       DECIMAL(10,2) NOT NULL DEFAULT 0,
  line_total             DECIMAL(12,2) NOT NULL,
  CONSTRAINT fk_items_order   FOREIGN KEY (order_id)   REFERENCES orders (id) ON DELETE CASCADE,
  CONSTRAINT fk_items_product FOREIGN KEY (product_id) REFERENCES products (id)
) ENGINE=InnoDB;

-- changed_by: NULL representa alteracao feita pelo sistema.
CREATE TABLE IF NOT EXISTS order_status_history (
  id         BIGINT       NOT NULL AUTO_INCREMENT PRIMARY KEY,
  order_id   BIGINT       NOT NULL,
  status_id  TINYINT      NOT NULL,
  changed_at DATETIME     NOT NULL,
  changed_by BIGINT       NULL,
  notes      VARCHAR(255) NULL,
  CONSTRAINT fk_history_order  FOREIGN KEY (order_id)  REFERENCES orders (id) ON DELETE CASCADE,
  CONSTRAINT fk_history_status FOREIGN KEY (status_id) REFERENCES order_statuses (id)
) ENGINE=InnoDB;
