import { createLocalVue, mount } from '@vue/test-utils'

import '@/store'
import Core from '@/core'
import Action from '@/models/Action'
import TaskRecordReview from '@/models/TaskRecordReview'
import Tip from '@/models/Tip'
import User from '@/models/User'
import AppSearchResults from '@/components/AppSearchResults'
import TaskRecordChanges from '@/components/TaskRecordChanges'
import TaskRecordReviewNotes from '@/components/TaskRecordReviewNotes'
import TipCard from '@/components/TipCard'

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
})
