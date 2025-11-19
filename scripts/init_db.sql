-- Database initialization script for PostgreSQL
-- Run this on your PostgreSQL server to create the database and user

-- Create database
CREATE DATABASE spotify_data;

-- Create user (change password!)
CREATE USER spotify_user WITH ENCRYPTED PASSWORD 'change_this_password';

-- Grant privileges
GRANT ALL PRIVILEGES ON DATABASE spotify_data TO spotify_user;

-- Connect to the database
\c spotify_data

-- Grant schema privileges
GRANT ALL ON SCHEMA public TO spotify_user;

-- Note: Tables will be created automatically by SQLAlchemy when the application first runs
