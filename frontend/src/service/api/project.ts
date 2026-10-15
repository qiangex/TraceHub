import { request } from '@/service/request'
import type { Project, ProjectPayload, ProjectSummary } from '@/typings/api'

export function fetchProjects() {
  return request<Project[]>({ url: '/projects', method: 'get' })
}

export function fetchProjectSummary() {
  return request<ProjectSummary[]>({ url: '/projects/summary', method: 'get' })
}

export function createProject(payload: ProjectPayload & { name: string }) {
  return request<Project>({ url: '/projects', method: 'post', data: payload })
}

export function updateProject(id: number, payload: ProjectPayload) {
  return request<Project>({ url: `/projects/${id}`, method: 'patch', data: payload })
}

export function deleteProject(id: number) {
  return request<void>({ url: `/projects/${id}`, method: 'delete' })
}
