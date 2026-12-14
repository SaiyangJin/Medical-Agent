ALTER TABLE app_user ADD COLUMN phone VARCHAR(20);

ALTER TABLE app_user ALTER COLUMN username DROP NOT NULL;
ALTER TABLE app_user ALTER COLUMN password DROP NOT NULL;

CREATE UNIQUE INDEX ux_app_user_phone ON app_user (phone);
