<script>
import { compact, get, filter, isEqual, keys, noop, uniqueId, values } from 'lodash'

import AppBreadcrumb from '@/components/AppBreadcrumb'
import AppHeader from '@/components/AppHeader'
import AppWaiter from '@/components/AppWaiter'
import CinematicView from '@/components/CinematicView'
import ShortkeyBadge from '@/components/ShortkeyBadge'
import TaskRecordReviewAppliedFilters from '@/components/TaskRecordReviewAppliedFilters'
import TaskRecordReviewAppliedSorting from '@/components/TaskRecordReviewAppliedSorting'
import TaskRecordReviewBulkChoiceForm from '@/components/TaskRecordReviewBulkChoiceForm'
import TaskRecordReviewCardWrapper from '@/components/TaskRecordReviewCardWrapper'
import TaskRecordReviewFilters from '@/components/TaskRecordReviewFilters'
import TaskRecordReviewPageParams from '@/components/TaskRecordReviewPageParams'
import TaskRecordReviewTutorial from '@/components/TaskRecordReviewTutorial'
import EmptyPlaceholder from '@/components/EmptyPlaceholder'
import taskRecordReviewFiltersMixin from '@/mixins/task-record-review-filters'
import ChoiceGroup from '@/models/ChoiceGroup'
import Task, { TaskStatusEnum } from '@/models/Task'
import TaskRecordReview from '@/models/TaskRecordReview'
import User from '@/models/User'

export default {
  name: 'TaskRecordReviewList',
  components: {
    AppBreadcrumb,
    AppHeader,
    AppWaiter,
    CinematicView,
    EmptyPlaceholder,
    ShortkeyBadge,
    TaskRecordReviewBulkChoiceForm,
    TaskRecordReviewCardWrapper,
    TaskRecordReviewAppliedFilters,
    TaskRecordReviewAppliedSorting,
    TaskRecordReviewFilters,
    TaskRecordReviewPageParams,
    TaskRecordReviewTutorial
  },
  mixins: [taskRecordReviewFiltersMixin],
  props: {
    taskId: {
      type: [Number, String]
    }
  },
  data() {
    return {
      countBy: [],
      pagination: null,
      selectedIds: {},
      showFilters: false,
      showCinematicView: false,
      taskRecordReviewIds: []
    }
  },
  computed: {
    selectAll: {
      set(checked) {
        this.taskRecordReviews.forEach(({ id }) => {
          this.$set(this.selectedIds, id, checked)
        })
      },
      get() {
        const selectedIds = values(this.selectedIds)
        return this.taskRecordReviews.length > 0 && compact(selectedIds).length === this.taskRecordReviews.length
      }
    },
    pageNumber() {
      return Number(this.$route.query['page[number]']) || 1
    },
    pageSize: {
      get() {
        return String(this.$route.query['page[size]'] || '10')
      },
      set(pageSize) {
        const query = { ...this.$route.query, 'page[size]': pageSize }
        this.$router.push({ path: this.$route.path, query }, noop)
      }
    },
    sort: {
      get() {
        return this.$route.query.sort || 'task_record__id'
      },
      set(sort) {
        if (isEqual({ ...this.$route.query, sort }, this.$route.query)) {
          const query = { 'page[size]': this.pageSize, ...this.routeFiltersQueryParams }
          this.$router.push({ path: this.$route.path, query }, noop)
        }
      }
    },
    hasSorting() {
      return this.sort !== 'task_record__id'
    },
    hasFilters() {
      return !!keys(this.routeFilters).length
    },
    hasSelectedAndLockedRecords() {
      return this.selectedAndLockedIdsCount > 0
    },
    hasSelectedRecords() {
      return this.selectedIdsCount > 0
    },
    showAppliedFilters() {
      return !this.showFilters && (this.hasFilters || this.hasSorting)
    },
    isBulkSelectChoiceFormDisabled() {
      return !this.isTaskOpen || !this.hasSelectedRecords || this.$wait.is(this.bulkSelectChoiceLoader)
    },
    selectedIdsCount() {
      return this.selectedIdsList.length
    },
    selectedAndLockedIdsCount() {
      return this.selectedAndLockedIdsList.length
    },
    selectedIdsList() {
      return Object.entries(this.selectedIds).reduce((list, [id, selected]) => {
        if (selected) {
          list.push(id)
        }
        return list
      }, [])
    },
    selectedAndLockedIdsList() {
      return filter(this.selectedIdsList, (id) => {
        return this.isTaskRecordReviewLocked(id)
      })
    },
    selectedAndUnlockedIdsList() {
      return filter(this.selectedIdsList, (id) => {
        return !this.isTaskRecordReviewLocked(id)
      })
    },
    filters() {
      // Method from the mixins
      return this.getTaskFilters(this.task)
    },
    otherQueryParams() {
      return Object.entries(this.$route.query).reduce((all, [key, value]) => {
        if (!this.isFiltersParam(this.filters, { key })) {
          all[key] = value
        }
        return all
      }, {})
    },
    routeFiltersQueryParams() {
      return Object.entries(this.$route.query).reduce((all, [key, value]) => {
        if (this.isFiltersParam(this.filters, { key })) {
          all[key] = value
        }
        return all
      }, {})
    },
    routeFilters: {
      get() {
        return Object.entries(this.$route.query).reduce((all, [key, value]) => {
          if (this.isFiltersParam(this.filters, { key })) {
            all[key] = value
          }
          return all
        }, {})
      },
      set(routeFiltersQueryParams) {
        if (!isEqual(routeFiltersQueryParams, this.routeFiltersQueryParams)) {
          const otherQueryParams = this.otherQueryParams
          const query = { ...otherQueryParams, ...routeFiltersQueryParams, 'page[number]': 1 }
          return this.$router.push({ path: this.$route.path, query }, noop)
        }
      }
    },
    appliedRouteFiltersQueryParams() {
      return this.mapRouteFiltersToAppliedQueryParams(this.routeFilters, this.task)
    },
    task() {
      return Task.query()
        .with('checkers')
        .with('choiceGroup')
        .with('choiceGroup.alternativeValues')
        .with('choiceGroup.choices')
        .find(this.taskId)
    },
    taskIsNotOpened() {
      return this.task.status !== TaskStatusEnum.OPEN
    },
    taskRecordReviews() {
      return TaskRecordReview.query().whereIdIn(this.taskRecordReviewIds).with('taskRecord').get()
    },
    taskRecordReviewsParams() {
      return {
        ...this.appliedRouteFiltersQueryParams,
        'filter[task_record__task]': this.taskId,
        'filter[checker]': User.me().id,
        'filter[search]': this.$route.query['filter[search]'],
        'page[size]': this.pageSize,
        'page[number]': this.pageNumber,
        sort: this.sort
      }
    },
    isTaskOpen() {
      return this.task && this.task.status === TaskStatusEnum.OPEN
    },
    trailingTaskRecordReview() {
      return this.taskRecordReviews[this.taskRecordReviews.length - 1]
    },
    fetchAllLoader() {
      return uniqueId('load-all-task-record-review-')
    },
    fetchTaskRecordReviewsLoader() {
      return uniqueId('load-task-record-review-')
    },
    bulkSelectChoiceLoader() {
      return uniqueId('bulk-select-choice-')
    },
    firstPendingTaskRecordReview() {
      return TaskRecordReview.query()
        .whereIdIn(this.taskRecordReviewIds)
        .where('status', 'PENDING')
        .where('locked', false)
        .first()
    },
    firstPendingTaskRecordReviewId() {
      return get(this, 'firstPendingTaskRecordReview.id')
    },
    filtersTogglerVariant() {
      return this.showFilters ? 'primary' : 'outline-primary'
    },
    tipQueryParams() {
      return { 'filter[task]': this.task?.id, 'filter[project]': this.task?.projectId }
    },
    selectedResults() {
      return this.$tc('taskRecordReviewList.selectedResults', this.selectedIdsCount)
    },
    lockedResults() {
      let lockedResults = ''
      if (this.taskIsNotOpened) {
        lockedResults = `(${this.$tc('taskRecordReviewList.lockedResults', this.selectedIdsCount)})`
      } else if (this.hasSelectedAndLockedRecords) {
        lockedResults = `(${this.$tc('taskRecordReviewList.lockedResults', this.selectedAndLockedIdsCount)})`
      }
      return lockedResults
    }
  },
  watch: {
    pageNumber(value) {
      if (this.pagination && this.pagination.page !== value) {
        return this.waitFor(this.fetchTaskRecordReviewsLoader, this.fetchTaskRecordReviews)
      }
    },
    pageSize() {
      return this.waitFor(this.fetchTaskRecordReviewsLoader, this.fetchTaskRecordReviews)
    },
    sort() {
      return this.waitFor(this.fetchTaskRecordReviewsLoader, this.fetchTaskRecordReviews)
    },
    routeFilters(value, previousValue) {
      if (!isEqual(value, previousValue)) {
        return this.waitFor(this.fetchTaskRecordReviewsLoader, this.fetchTaskRecordReviews)
      }
    },
    taskRecordReviewIds(value) {
      // Maintain a clean list of selected ids
      Object.entries(this.selectedIds).forEach(([id]) => {
        // The task record review is not present on the page anymore...
        // It needs to be deleted from the list of selected id!
        if (!value.includes(id)) {
          this.$delete(this.selectedIds, id)
        }
      })
    }
  },
  created() {
    this.$root.$on('prophecies::toggleCinematicView', () => {
      this.showCinematicView = !this.showCinematicView
    })
    return this.setup()
  },
  methods: {
    async setup() {
      try {
        await this.waitFor(this.fetchAllLoader, this.fetchAll)
        this.$core.setPageTitle(this.task.name)
      } catch (error) {
        const title = this.$t('general.unableToFindThisResource')
        this.$router.replace({ name: 'error', params: { title, error } })
      }
    },
    applyFilters(query) {
      return this.$router.push({ path: this.$route.path, query }, noop)
    },
    applyPageParams({ pageSize, sort }) {
      this.$bvModal.hide('modal-page-params')
      const query = { ...this.$route.query, 'page[size]': pageSize, sort }
      return this.$router.push({ path: this.$route.path, query }, noop)
    },
    clearFilters() {
      this.$set(this, 'routeFilters', {})
    },
    async fetchTask() {
      const params = { include: 'project,checkers,templateSetting' }
      return Task.api().find(this.taskId, { params })
    },
    async fetchChoiceGroup() {
      const params = { include: 'alternative_values,choices' }
      return ChoiceGroup.api().find(this.task.choiceGroupId, { params })
    },
    async fetchTaskRecordReviews() {
      const params = this.taskRecordReviewsParams
      const { response } = await TaskRecordReview.api().get('', { params })
      const countBy = get(response, 'data.meta.countBy', null)
      const pagination = get(response, 'data.meta.pagination', null)
      const taskRecordReviewIds = get(response, 'data.data', []).map((t) => t.id)
      this.$set(this, 'countBy', countBy)
      this.$set(this, 'pagination', pagination)
      this.$set(this, 'taskRecordReviewIds', taskRecordReviewIds)
    },
    async goToPage(pageNumber) {
      const query = { ...this.$route.query, 'page[number]': pageNumber }
      await this.$router.push({ path: this.$route.path, query }, noop)
    },
    async goToNextPage() {
      const currentPage = parseInt(this.pageNumber)
      // Don't go to a page if it doesn't exist
      if (currentPage < parseInt(this.pagination.pages)) {
        return this.goToPage(currentPage + 1)
      }
    },
    async goToPreviousPage() {
      const currentPage = parseInt(this.pageNumber)
      // Don't go to a page if it doesn't exist
      if (currentPage > 1) {
        return this.goToPage(currentPage - 1)
      }
    },
    async scrollToActiveTaskRecordReviewCard({ id }) {
      if (!this.firstPendingTaskRecordReview && this.isTrailingTaskRecordReview(id)) {
        return this.goToNextPage()
      }
      const selector = '.task-record-review-card--active'
      const element = this.$el.querySelector(selector)
      const options = { behavior: 'smooth', block: 'center' }
      if (element) {
        element.scrollIntoView(options)
      }
    },
    isTaskRecordReviewActive(id) {
      const isSelected = this.isTaskRecordReviewSelected(id)
      return !this.showCinematicView && !isSelected && this.firstPendingTaskRecordReviewId === id
    },
    isTrailingTaskRecordReview(id) {
      return this.trailingTaskRecordReview.id === id
    },
    isTaskRecordReviewSelected(id) {
      return !!this.selectedIds[id]
    },
    isTaskRecordReviewLocked(id) {
      const review = TaskRecordReview.query().with('taskRecord').find(id)
      // When task record is not found, we assume the review is not locked
      return get(review, 'taskRecord.locked', false)
    },
    isTaskRecordReviewFrozen(id) {
      const isLoading = this.$wait.is(this.bulkSelectChoiceLoader)
      return isLoading && this.isTaskRecordReviewSelected(id)
    },
    selectTaskRecordReview(id, toggler) {
      this.$set(this.selectedIds, id, toggler)
    },
    async bulkSelectChoiceWithLoader(data) {
      this.$wait.start(this.bulkSelectChoiceLoader)
      try {
        await this.bulkSelectChoice(data)
      } catch (error) {
        this.displayBulkSelectChoiceError(error)
      } finally {
        this.$wait.end(this.bulkSelectChoiceLoader)
      }
    },
    displayBulkSelectChoiceError(error) {
      const message = get(error, 'response.data.errors[0].detail', error.message)
      const options = { title: '⛔ Bulk update', variant: 'warning', appendToast: true }
      this.$bvToast.toast(message, options)
    },
    async bulkSelectChoice(data) {
      // Avoid trying to update locked reviews
      const ids = this.selectedAndUnlockedIdsList
      // We use a dedicated method that will format the data for the JSONAPI spec
      // and return the updated object (the store shall be updated as well).
      //
      // This is done from the TaskRecordReview model, which under the hood uses
      // the Operation model for bulk operations.
      await TaskRecordReview.api().bulkSelectChoice(ids, data)
      // Operation endpoint does not return updated record,
      // so we need to fetch them ourselves
      await this.fetchTaskRecordReviews()
    },
    async fetchAll() {
      await this.fetchTask()
      await this.fetchChoiceGroup()
      await this.fetchTaskRecordReviews()
    },
    async waitFor(loader, fn) {
      this.$wait.start(loader)
      await fn()
      this.$wait.end(loader)
    },
    toggleFilters() {
      this.showFilters = !this.showFilters
    },
    toggleSelectAll() {
      this.selectAll = !this.selectAll
    }
  }
}
</script>

<template>
  <div class="task-record-review-list">
    <b-modal
      v-if="pagination"
      v-model="showCinematicView"
      content-class="bg-transparent border-0 shadow-none"
      dialog-class="mw-100 mx-5"
      header-class="border-0 p-0"
      hide-backdrop
      hide-footer
      body-class="px-0"
      lazy
      modal-class="task-record-review-list__cinematic-view"
      no-close-on-backdrop
      no-close-on-esc
      size="xl"
    >
      <template #modal-header="{ close }">
        <b-button variant="link" class="p-0" @click="close()">
          {{ $t('taskRecordReviewList.backToListView') }}
        </b-button>
      </template>
      <cinematic-view
        :buzy="$wait.is(fetchTaskRecordReviewsLoader)"
        :page-number="Number(pageNumber)"
        :total-rows="pagination.count"
        :per-page="Number(pageSize)"
        :task-record-review-ids="taskRecordReviewIds"
        @previousPage="goToPreviousPage"
        @nextPage="goToNextPage"
      />
    </b-modal>
    <div class="d-flex align-items-center">
      <app-breadcrumb v-if="task">
        {{ task.name }}
      </app-breadcrumb>
      <app-header class="flex-grow-1" :tip-query-params="tipQueryParams" />
    </div>
    <div class="task-record-review-list__container">
      <div class="container-fluid p-5">
        <app-waiter :loader="fetchAllLoader" waiter-class="my-5 mx-auto d-block">
          <div v-if="task && task.userTaskRecordsCount">
            <div v-if="pagination" class="row mb-4">
              <div class="d-none d-lg-block col-lg-3">
                <b-btn variant="outline-dark" class="border" tag="label">
                  <span class="custom-control custom-checkbox">
                    <input id="select-all-input" v-model="selectAll" class="custom-control-input" type="checkbox" />
                    <div
                      class="task-record-review-list__container__select-all custom-control-label"
                      for="select-all-input"
                    >
                      {{ $tc('taskRecordReviewList.selectAll', taskRecordReviews.length) }}
                      <shortkey-badge
                        v-shortkey="['ctrl', 'a']"
                        :value="['Ctrl', 'a']"
                        class="ml-2"
                        @shortkey.native="toggleSelectAll()"
                      />
                    </div>
                  </span>
                </b-btn>
              </div>
              <div v-if="pagination" class="col-8 col-lg-6 text-lg-center">
                <div class="task-record-review-list__container__pagination">
                  <custom-pagination
                    compact
                    class="pl-0"
                    :value="Number(pageNumber)"
                    :total-rows="pagination.count"
                    :per-page="Number(pageSize)"
                    @input="goToPage"
                  />
                  <b-button
                    v-b-modal.modal-page-params
                    variant="link"
                    class="task-record-review-list__container__pagination__toggler text-secondary px-2"
                  >
                    <settings-icon size="1.5x" />
                  </b-button>
                  <b-modal id="modal-page-params" hide-header hide-footer>
                    <task-record-review-page-params
                      class="task-record-review-list__container__pagination__params"
                      :page-size="pageSize"
                      :sort="sort"
                      @submit="applyPageParams"
                      @cancel="$bvModal.hide('modal-page-params')"
                    />
                  </b-modal>
                </div>
              </div>
              <div class="col-4 col-lg-3 d-flex">
                <div class="ml-auto">
                  <b-btn :variant="filtersTogglerVariant" class="border font-weight-bold" @click="toggleFilters">
                    <filter-icon size="1x" class="mr-1" />
                    {{ $t('taskRecordReviewList.filters') }}
                  </b-btn>
                </div>
              </div>
            </div>
            <b-collapse :visible="showFilters">
              <task-record-review-filters :route-filters.sync="routeFilters" :task-id="taskId" />
            </b-collapse>
            <ul v-if="pagination" class="list-inline d-flex align-items-center">
              <li class="list-inline-item font-weight-bold">{{ pagination.count }} results</li>
              <li class="list-inline-item">
                <b-btn v-if="hasFilters" variant="link" @click="clearFilters()">
                  {{ $t('taskRecordReviewList.clearFilters') }}
                </b-btn>
              </li>
              <li class="list-inline-item">
                <task-record-review-applied-sorting :sort.sync="sort" class="d-inline-block" />
              </li>
              <li
                v-if="hasSelectedRecords"
                class="task-record-review-list__container__selected-results list-inline-item font-weight-bold"
              >
                {{ selectedResults }} {{ lockedResults }}
              </li>
            </ul>
            <b-collapse :visible="showAppliedFilters">
              <task-record-review-applied-filters
                :route-filters.sync="routeFilters"
                :task-id="taskId"
                class="d-inline-block"
              />
            </b-collapse>
            <b-collapse :visible="hasSelectedRecords">
              <task-record-review-bulk-choice-form
                class="pb-4 pt-3"
                :disabled="isBulkSelectChoiceFormDisabled"
                :task-id="taskId"
                activate-shortkeys
                @submit="bulkSelectChoiceWithLoader"
              />
            </b-collapse>
            <task-record-review-tutorial />
            <app-waiter :loader="fetchTaskRecordReviewsLoader" waiter-class="my-5 mx-auto d-block">
              <div v-for="{ id } in taskRecordReviews" :key="id" class="mb-5">
                <task-record-review-card-wrapper
                  :task-record-review-id="id"
                  :active="isTaskRecordReviewActive(id)"
                  :selected="isTaskRecordReviewSelected(id)"
                  :frozen="isTaskRecordReviewFrozen(id)"
                  @update="scrollToActiveTaskRecordReviewCard({ id })"
                  @update:selected="selectTaskRecordReview(id, $event)"
                />
              </div>
              <custom-pagination
                v-if="pagination"
                compact
                :value="Number(pageNumber)"
                :total-rows="pagination.count"
                :per-page="Number(pageSize)"
                @input="goToPage"
              />
            </app-waiter>
          </div>
          <empty-placeholder v-else :title="$t('taskRecordReviewList.noRecordsAssigned')" />
        </app-waiter>
      </div>
    </div>
  </div>
</template>

<style lang="scss">
.task-record-review-list {
  &__cinematic-view {
    background: $primary-10;
  }

  &__container {
    &__pagination {
      display: inline-flex;
      align-items: center;
    }

    &__selected-results {
      text-decoration: underline;
    }
  }
}
</style>
