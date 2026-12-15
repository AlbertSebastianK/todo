import { request } from './client'

export interface User {
  id: string
  username: string
}

export const getMe = () => request<User>('GET', '/auth/me')

export const register = (username: string, password: string) =>
  request<User>('POST', '/auth/register', { username, password })

export const login = (username: string, password: string) =>
  request<void>('POST', '/auth/login', { username, password })

export const logout = () => request<void>('POST', '/auth/logout')
