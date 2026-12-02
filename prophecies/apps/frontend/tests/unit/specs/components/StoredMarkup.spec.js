import { createLocalVue, mount } from '@vue/test-utils'

import '@/store'
import Core from '@/core'
import Action from '@/models/Action'
import TaskRecordReview from '@/models/TaskRecordReview'
import Tip from '@/models/Tip'
import User from '@/models/User'
import UserNotification from '@/models/UserNotification'
import AppSearchResults from '@/components/AppSearchResults'
import HistoryListItem from '@/components/HistoryListItem'
import TaskRecordChanges from '@/components/TaskRecordChanges'
import TaskRecordReviewNotes from '@/components/TaskRecordReviewNotes'
import TipCard from '@/components/TipCard'
import UserNotificationLink from '@/components/UserNotificationLink'

const NOTE = '<img src=x onerror=alert(document.domain)>'
const ALTERNATIVE_VALUE = '<svg onload=alert(1)>'

function mountWithCore(component, propsData) {
  const localVue = createLocalVue()
  const { i18n, store, router, wait } = Core.init(localVue).useAll()
  return mount(component, { localVue, propsData, i18n, store, router, wait })
}

describe('stored markup is rendered as text', () => {
  beforeEach(() => {
    User.insert({ data: { id: '1', username: 'victim', isMe: true } })
    User.insert({ data: { id: '2', username: 'attacker' } })
  })

  afterEach(() => {
    Action.deleteAll()
    TaskRecordReview.deleteAll()
    Tip.deleteAll()
    User.deleteAll()
    UserNotification.deleteAll()
  })

  it('shows the note of another checker as text', () => {
    TaskRecordReview.insert({ data: { id: '10', taskRecordId: '5', checkerId: '1', note: 'mine' } })
    TaskRecordReview.insert({ data: { id: '11', taskRecordId: '5', checkerId: '2', note: NOTE } })
    const wrapper = mountWithCore(TaskRecordReviewNotes, { taskRecordReviewId: '10' })
    const note = wrapper.find('.task-record-review-notes__item__note__wrapper')
    expect(note.find('img').exists()).toBe(false)
    expect(note.text()).toContain(NOTE)
  })

  it('keeps mentions highlighted in a note', () => {
    TaskRecordReview.insert({ data: { id: '10', taskRecordId: '5', checkerId: '1', note: 'mine' } })
    TaskRecordReview.insert({ data: { id: '11', taskRecordId: '5', checkerId: '2', note: 'hello @victim' } })
    const wrapper = mountWithCore(TaskRecordReviewNotes, { taskRecordReviewId: '10' })
    const note = wrapper.find('.task-record-review-notes__item__note__wrapper')
    expect(note.find('.mention--is-me').text()).toBe('@victim')
  })

  it('shows the alternative value in the history as text', () => {
    Action.insert({
      data: {
        id: '100',
        verb: 'selected',
        actorId: '2',
        targetId: '11',
        targetType: 'TaskRecordReview',
        data: { alternative_value: ALTERNATIVE_VALUE },
        timestamp: '2026-11-27T10:00:00Z'
      }
    })
    const wrapper = mountWithCore(TaskRecordChanges, { actionIds: ['100'] })
    const item = wrapper.find('.task-record-review-changes__actions__item__content')
    expect(item.find('svg').exists()).toBe(false)
    expect(item.text()).toContain(ALTERNATIVE_VALUE)
  })

  it('drops raw HTML from a tip description', () => {
    Tip.insert({ data: { id: '7', name: 'tip', description: `hello ${NOTE}`, creatorId: '2' } })
    const wrapper = mountWithCore(TipCard, { tipId: '7' })
    const img = wrapper.find('.tip-card img[onerror]')
    expect(img.exists()).toBe(false)
  })

  it('keeps Markdown in a tip description', () => {
    Tip.insert({ data: { id: '7', name: 'tip', description: 'hello **world**', creatorId: '2' } })
    const wrapper = mountWithCore(TipCard, { tipId: '7' })
    expect(wrapper.find('.tip-card p strong').text()).toBe('world')
  })

  it('escapes the original value before highlighting the search query', () => {
    const highlight = AppSearchResults.methods.highlight
    const html = highlight.call({ query: 'paris' }, `Paris ${NOTE}`)
    expect(html).toContain('<mark class="p-0">Paris</mark>')
    expect(html).not.toContain('<img')
  })
  it('shows a tip name in the history as text', () => {
    const creator = { id: '2', displayName: 'attacker' }
    const propsData = { type: 'tip', link: '#/tips/1', creator, timestamp: '2026-11-27', value: NOTE }
    const wrapper = mountWithCore(HistoryListItem, propsData)
    expect(wrapper.find('p span img').exists()).toBe(false)
    expect(wrapper.find('p span').text()).toContain(NOTE)
  })

  it('shows the name of the user in a notification as text', () => {
    User.update({ where: '2', data: { firstName: NOTE } })
    const action = { id: '100', verb: 'mentioned', actorId: '2', targetType: 'User', actionObjectType: 'Tip' }
    Action.insert({ data: action })
    UserNotification.insert({ data: { id: '50', actionId: '100' } })
    const wrapper = mountWithCore(UserNotificationLink, { notificationId: '50' })
    const description = wrapper.find('.user-notification-link__description')
    expect(description.find('img').exists()).toBe(false)
    expect(description.text()).toContain(NOTE)
  })
})
